"""Start, resume or inspect the four-pass RxR handback experiment."""
import argparse
from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone

from prepare import BASE, HERE, OUT, ROOT, RUNTIME, digest, read, save

RUNNER = Path(__file__).resolve()
ACTIVATE = BASE / "envs/activate-streamvln.sh"
NAV_PY = BASE / "envs/streamvln/bin/python"
DEPS = BASE / "envs/runtime/rxr-rsi-deps"


def now():
    return datetime.now(timezone.utc).isoformat()


def status(phase, **kwargs):
    p = OUT / "status.json"
    data = read(p) if p.is_file() else {}
    empty = dict(scored=0,successes=0,sr=None,mean_spl=None)
    for name in ("current", "full_control", "original"):
        data.setdefault(name, empty)
    save(p,dict(data,phase=phase,updated=now(),supervisor=os.getpid(),**kwargs))


def resources(stack):
    slots = (5, 7)
    for index in slots:
        handle = stack.enter_context(open(f"/tmp/vln_2026_gpu_{index}.lock", "a"))
        fcntl.flock(handle, fcntl.LOCK_EX)
    while True:
        report = subprocess.check_output(["nvidia-smi", "--query-gpu=index,uuid,memory.free",
                                           "--format=csv,noheader,nounits"],text=True)
        cards = {}
        for line in report.splitlines():
            index, uuid, free = (v.strip() for v in line.split(","))
            if int(index) in slots:
                cards[int(index)] = dict(index=int(index), uuid=uuid, free=int(free))
        if set(cards) != set(slots):
            raise RuntimeError("Physical GPU 5 or 7 is unavailable")
        qwen = max(cards.values(), key=lambda c:c["free"])
        if qwen["free"] >= 32500 and min(c["free"] for c in cards.values()) >= 20000:
            return qwen, [cards[index] for index in slots]
        status("waiting_for_gpus", cards=cards)
        time.sleep(15)


def protocol():
    paths = [RUNNER,HERE/"prepare.py", HERE/"workspace.py",HERE/"codex_agent.py",HERE/"rounds.py",
             ROOT/"core/rxr_handoff.py",ROOT/"core/recovery_harness.py", ROOT/"scripts/run_rxr_recovery_harness.py",
             ROOT/"backbone/streamvln/streamvln/streamvln_eval_rxr.py"]
    code = {str(p.relative_to(ROOT)):digest(p) for p in paths}
    bundle_paths = [RUNTIME/name for name in ("config.json","archived_service.json","codex_chat_template.jinja",
                                               "select.txt","dedup.txt","verdict.txt","launch.py")]
    bundle_paths.extend(sorted((RUNTIME/"source/runtime").rglob("*.py")))
    bundle = {str(p.relative_to(RUNTIME)):digest(p) for p in bundle_paths}
    data = dict(cohort=20,rounds=4,model="gpt-6.2-sol",effort="low",launcher=str(BASE/"codex/bin/codex-peng"),
                proxy="127.0.0.1:17890",seed=100,budget=300,max_interventions=3,
                lane_gpus=[5,7], lane_assignment="alternating frozen order", shared_bank_rounds=["W0","W1","W2","W3"],scoring="native RxR; same episode and seed",
                supervision=bundle, selection_sha256=digest(HERE/"selection.json"),
                git=subprocess.check_output(["git","-C",str(ROOT),"rev-parse","HEAD"],text=True).strip(),
                source_sha256=code)
    manifest=OUT/"protocol.json"
    if manifest.is_file() and read(manifest)!=data:
        raise RuntimeError("Run sources or frozen inputs changed since registration")
    if not manifest.exists():
        for p in paths:
            dest=OUT/"source"/p.relative_to(ROOT)
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(p,dest)
        save(manifest,data)


def supervisor():
    if (OUT/"status.json").is_file() and read(OUT/"status.json").get("phase")=="completed":
        return
    if not (OUT/"inputs.json").exists():
        status("preparing_inputs")
        subprocess.run([str(BASE/".config/modelscope/run"),str(NAV_PY),"-Bu",str(HERE/"prepare.py")],check=True)
    protocol()
    sys.path[:0]=[str(ROOT/"scripts"),str(ROOT),str(RUNTIME),str(DEPS)]
    import launch as restored
    from core.paths import ensure_data_links, model_environment, model_root
    from rounds import initial_bank, report, evolve
    initial_bank()
    ensure_data_links("streamvln","rxr")
    with ExitStack() as stack:
        qwen,devices=resources(stack)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        service=Path(tempfile.mkdtemp(prefix="service-",dir=OUT))
        config=read(RUNTIME/"config.json")
        config["endpoint"]=f"http://127.0.0.1:{port}/v1/chat/completions"
        save(service/"config.json",config)
        (service/"source").symlink_to(RUNTIME/"source",target_is_directory=True)
        for name in config["prompts"].values():
            shutil.copyfile(RUNTIME/name,service/name)
        spec=restored.service_command(port)
        # The supervisor shares one card with a navigation lane. Keep its weights,
        # prompts, decoder settings and seed; offload part of its weights to host RAM.
        for flag,value in (("--cpu-offload-gb","0"),("--gpu-memory-utilization","0.24"),
                           ("--max-model-len","16384"),("--limit-mm-per-prompt",'{"image":8,"video":0}')):
            spec[spec.index(flag)+1] = value
        spec += ["--offload-backend", "prefetch", "--offload-group-size", "1",
                 "--offload-num-in-group", "1", "--offload-prefetch-step", "1",
                 "--kv-cache-memory-bytes","1610612736"]
        save(service/"service.json",dict(qwen=qwen,lanes=devices,command=spec,started=now()))
        clean={k:v for k,v in os.environ.items() if "proxy" not in k.lower()
               and k not in ("PYTHONPATH","VIRTUAL_ENV","MODELSCOPE_API_TOKEN","HF_TOKEN","OPENAI_API_KEY")}
        clean.update(CUDA_VISIBLE_DEVICES=str(qwen["index"]),CUDA_DEVICE_ORDER="PCI_BUS_ID",HF_HUB_OFFLINE="1",
                     TRANSFORMERS_OFFLINE="1",TOKENIZERS_PARALLELISM="false",OMP_NUM_THREADS="4")
        command=["bash","-c",'source "$1"; shift; export PATH="$QWEN_VENV/bin:$PATH"; exec "$@"',
                 "qwen",str(RUNTIME/"qwen.env"),*spec]
        status("loading_qwen",service=service.name,qwen_gpu=qwen["index"],nav_gpus=[5,7])
        q=restored.spawn(stack,command,clean,RUNTIME,service/"qwen.log")
        cases = read(HERE/"selection.json")["cases"]
        workers = {}
        def start_lane(lane, generation):
            gpu = devices[lane]
            env = model_environment("streamvln",gpu["index"])
            env.update(CUDA_VISIBLE_DEVICES=gpu["uuid"], CUDA_DEVICE_ORDER="PCI_BUS_ID",
                       PYTHONPATH=os.pathsep.join([str(DEPS),str(ROOT/"scripts"),env["PYTHONPATH"]]))
            cmd = [str(NAV_PY),"-Bu",str(RUNNER),"worker","--gpu",str(gpu["index"]),
                   "--lane",str(lane),"--config",str(service/"config.json")]
            path = service / f"navigation_gpu{gpu['index']}_{generation}.log"
            return restored.spawn(stack,cmd,env,model_root("streamvln"),path)
        for lane in (0,1):
            workers[lane] = start_lane(lane,1)
        retries = [0,0]
        for number in range(1,5):
            rd = OUT/f"round_{number}"
            rd.mkdir(exist_ok=True)
            last = None
            while True:
                if q.poll() is not None:
                    raise RuntimeError("Qwen exited: " + str(service/"qwen.log"))
                for lane,w in list(workers.items()):
                    if w.poll() not in (None,0):
                        if retries[lane] >= 2:
                            raise RuntimeError(f"Navigation lane {lane} exited; see {service}")
                        retries[lane] += 1
                        workers[lane] = start_lane(lane,retries[lane]+1)
                active = {}
                for gpu in devices:
                    lp = OUT/f"lane_{gpu['index']}.json"
                    if lp.exists():
                        active[str(gpu["index"])] = read(lp)
                n = len(list(rd.glob("R*/score.json")))
                state = (n, json.dumps(active,sort_keys=True))
                if state != last:
                    report(rd,cases,"running",active)
                    last = state
                if n == len(cases):
                    break
                if all(w.poll() == 0 for w in workers.values()):
                    raise RuntimeError("Both lanes exited before the round was scored")
                time.sleep(5)
            report(rd,cases,"round_scored")
            if number < 4:
                report(rd,cases,"improving")
                for retry in range(3):
                    try:
                        evolve(number,rd,cases)
                        break
                    except RuntimeError:
                        if retry == 2:
                            raise
                        time.sleep(30)
        report(OUT/"round_4",cases,"completed")


def start():
    OUT.mkdir(parents=True,exist_ok=True)
    lock=(OUT/"queue.lock").open("a")
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        print("Queue is already active:",OUT/"status.json")
        return
    if (OUT/"status.json").is_file() and read(OUT/"status.json").get("phase")=="completed":
        print("Four rounds already completed:",OUT/"status.json")
        return
    command=["bash","-c",'source "$1"; shift; exec "$@"',"queue",str(ACTIVATE),str(NAV_PY),"-Bu",
             str(RUNNER),"supervise","--lock-fd",str(lock.fileno())]
    with (OUT/"queue.log").open("ab") as log:
        p=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=log,stderr=log,cwd=ROOT,
                           start_new_session=True,pass_fds=(lock.fileno(),))
    print("Supervisor",p.pid,OUT/"status.json")


if __name__=="__main__":
    os.umask(0o077)
    signal.signal(signal.SIGTERM,lambda *_: sys.exit(143))
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("start","status","supervise","worker"))
    parser.add_argument("--lock-fd",type=int)
    parser.add_argument("--lane",type=int,choices=(0,1))
    parser.add_argument("--gpu",type=int)
    parser.add_argument("--config",type=Path)
    a=parser.parse_args()
    if a.action=="start":
        start()
    elif a.action=="status":
        p=OUT/"status.json"
        data=read(p) if p.is_file() else {"phase":"not_started"}
        if data.get("phase")=="running" and data.get("active"):
            from rounds import interventions,timing
            for act in data["active"].values():
                if act.get("phase") == "running":
                    case=OUT/f"round_{act['round']}"/act["case"]/act["attempt"]
                    act.update(interventions=interventions(case),timing=timing(case))
        print(json.dumps(data,indent=2))
    elif a.action=="supervise":
        if a.lock_fd is None:
            parser.error("Use start to acquire the queue lock")
        try:
            with os.fdopen(a.lock_fd,"a"):
                supervisor()
        except Exception as exc:
            status("interrupted",error=str(exc))
            raise
    else:
        from rounds import evaluate_batch
        evaluate_batch(a.gpu,a.config,a.lane)
