"""One frozen-W7 run. Three resident navigation workers share one queue."""
from concurrent.futures import Future
from contextlib import ExitStack
import fcntl
import getpass
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tarfile
import time
import traceback
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
OLD = HERE.parent / "run_20261213_terra_w7_frozen3_01"
SOURCE = OUT.parent / OLD.name
sys.path.insert(0,str(OLD))
import launch_frozen as services
from trial import BANK, DIGEST, entry, rsi

services.OUT = OUT
read,save = rsi.read,rsi.save
args = SimpleNamespace(harness="responses", responses_endpoint="https://cf.api.fan/v1/responses",
                       bank=BANK, rounds=1, qwen_endpoints=None, run_id="w7_shared")
entry.configure(args)
rsi.OUT = rsi.terra.OUT = rsi.full.OUT = rsi.queue.OUT = rsi.rounds.OUT = OUT
rsi.full.ROUNDS = 8
def select_cards(gpus, reserved=()):
    order = sorted((i for i,v in gpus.items() if i not in reserved),
                   key=lambda i:gpus[i]["free"],reverse=True)
    # Do not reserve cards while waiting. Preserve three full-model navigation lanes.
    candidates=[i for i in order if gpus[i]["free"]>=35000 and gpus[i]["util"]<80]
    for n in range(min(3,len(candidates)),int(not reserved)-1,-1):
        qwen=candidates[:n]
        rest=[i for i in order if i not in qwen]
        nav=[i for i in rest if gpus[i]["free"]>=18000][:3]
        rec=[i for i in rest if i not in nav and gpus[i]["free"]>=8500][:2]
        if len(nav)==3 and rec and sum((gpus[i]["free"]-3000)//2400 for i in rec)>=3:
            return qwen,nav,rec
    return None


def resources(stack):
    scores = [read(p) for p in (OUT/"round_8").glob("*/score.json")]
    state = dict(phase="waiting_for_gpus",pid=os.getpid(),bank="W7",round=8,episodes=100,
                 current=rsi.rounds.metrics(scores),original=rsi.rounds.metrics(r["original"] for r in scores),
                 limits=dict(navigation=3,recovery=3),active=[])
    while True:
        gpus=services.gpu_info()
        save(OUT/"status.json",dict(state,gpus=gpus,updated=rsi.now()))
        cards=select_cards(gpus)
        if cards:
            hosts,nav,rec=cards
            with ExitStack() as locks:
                try:
                    for gpu in hosts+rec+nav:
                        services.reserve(locks,gpu)
                except BlockingIOError:
                    pass
                else:
                    # Release test locks before starting the workers, who acquire their own.
                    locks.close()
                    try:
                        for gpu in hosts+rec:
                            services.reserve(locks,gpu)
                    except BlockingIOError:
                        pass
                    else:
                        stack.enter_context(locks.pop_all())
                        return gpus,hosts,nav,rec
        time.sleep(15)



def import_scores():
    cases = {r["case"]:r for r in read(SOURCE/"trial_1/cohort.json")["cases"]}
    assert len(cases)==100
    for i in range(1,4):
        expected = dict(harness=args.harness, model=rsi.queue.MODEL, effort=rsi.queue.EFFORT,
                        service_tier=rsi.terra.TIER, endpoint=rsi.queue.RESPONSES_ENDPOINT,
                        start_bank="W7",sha256=DIGEST,source=str(BANK.resolve()))
        if read(SOURCE/f"trial_{i}/harness.json") != expected:
            raise ValueError("Imported trial is incompatible with the shared W7 configuration")
    marker=OUT/"harness.json"
    if marker.exists() and read(marker)!=expected:
        raise ValueError("Shared queue configuration changed")
    if not marker.exists():
        save(marker,expected)
    chosen = {}
    sources = sorted(SOURCE.glob("trial_?/round_8/episode-*/score.json"),
                     key=lambda p:(p.stat().st_mtime_ns,str(p)))
    for p in sources:
        case = p.parent.name
        if case in chosen:
            continue
        meta = read(p.parents[2]/"harness.json")
        if (meta["sha256"],meta["model"],meta["effort"],meta["service_tier"],meta["harness"]) != (
                DIGEST,rsi.queue.MODEL,rsi.queue.EFFORT,"default","responses"):
            raise ValueError(f"Bad provenance: {p}")
        result = read(p)
        rsi.rounds.verify(cases[case],result)
        attempt = p.parent/result["attempt"]
        if result["interventions"] and read(attempt/"bank.json")["sha256"]!=DIGEST:
            raise ValueError("Memory mismatch")
        dest = OUT/"round_8"/case
        dest.mkdir(exist_ok=True,parents=True)
        link = dest/attempt.name
        if not link.exists():
            link.symlink_to(attempt, target_is_directory=True)
        if link.resolve()!=attempt.resolve():
            raise ValueError("Incompatible attempt")
        if (dest/"score.json").exists():
            if read(dest/"score.json")!=result:
                raise ValueError("Refusing to overwrite score")
        else:
            save(dest/"score.json",result)
        chosen[case] = str(p.relative_to(SOURCE))
    save(OUT/"imported.json",dict(source=str(SOURCE),method="earliest_score_mtime_ns",available=len(sources),
                                  unique=len(chosen),selected=chosen))
    print(rsi.now(),"Imported",len(chosen),"unique scores from",len(sources),flush=True)


def run():
    if not read(entry.BASELINE/"validation.json")["passed"] or entry.validate_bank(BANK)!=(7,DIGEST):
        raise RuntimeError("Baseline or W7 mismatch")
    if (OUT/"round_8/summary.json").is_file():
        return
    key = getpass.getpass("Recovery API key: ")
    if not key:
        raise RuntimeError("Missing key")
    OUT.mkdir(exist_ok=True,parents=True)
    with ExitStack() as stack:
        lock = stack.enter_context((OUT/"queue.lock").open("a"))
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if not (OUT/"policy.json").exists():
            save(OUT/"policy.json",dict(policy=rsi.POLICY))
        import_scores()
        services.snapshot()
        with tarfile.open(OUT/f"source-{services.stamp}.tar.gz","r:gz") as src:
            assert str(Path(rsi.queue.__file__).relative_to(ROOT)) in src.getnames()
        shutil.copyfile(__file__,OUT/f"shared-{services.stamp}.py")
        # Keep this queue alive when other jobs allocate memory during vLLM initialization.
        startup=0
        while True:
            startup+=1
            with ExitStack() as batch:
                gpus,hosts,nav,rec=resources(batch)
                services.stamp=time.strftime("%Y%m%dT%H%M%SZ",time.gmtime())
                cfg=dict(start=rsi.now(),pid=os.getpid(),git=subprocess.check_output(
                    ["git","rev-parse","HEAD"],text=True).strip(),bank="W7",sha256=DIGEST,model=rsi.queue.MODEL,
                    effort=rsi.queue.EFFORT,service_tier=rsi.terra.TIER,seed=100,improver=False,harness=args.harness,
                    queues=1,episodes=100,navigation=nav,recovery=rec,account_limit=3,gpus=gpus,
                    qwen=list(hosts),phase="loading",startup=startup)
                save(OUT/"launch.json",cfg)
                qwen={gpu:services.qwen(batch,gpu) for gpu in hosts}
                deadline=time.monotonic()+720
                ready_hosts=set()
                while qwen:
                    for gpu,(proc,port) in list(qwen.items()):
                        if proc.poll() is not None or (gpu not in ready_hosts and time.monotonic()>deadline):
                            services.launch.stop(proc)
                            ready_hosts.discard(gpu)
                            del qwen[gpu]
                            print(rsi.now(),"Supervisor unavailable",gpu,proc.returncode,flush=True)
                        elif gpu not in ready_hosts and services.launch.ready(port,"route53-qwen27b"):
                            ready_hosts.add(gpu)
                            print(rsi.now(),"Supervisor ready",gpu,flush=True)
                    if not qwen:
                        break
                    state=read(OUT/"status.json")
                    save(OUT/"status.json",dict(state,phase="loading_supervisors",updated=rsi.now(),
                                                qwen=list(qwen),ready=sorted(ready_hosts)))
                    if ready_hosts==set(qwen):
                        current=services.gpu_info()
                        options=sorted((i for i in current if i not in hosts+rec and current[i]["free"]>=18000),
                                       key=lambda i:current[i]["free"],reverse=True)
                        if len(options)>=3 and sum(max(0,(current[i]["free"]-3000)//2400) for i in rec)>=3:
                            nav=options[:3]
                            cfg.update(navigation=nav,qwen=list(qwen))
                            stack.enter_context(batch.pop_all())
                            break
                        if time.monotonic()>deadline:
                            qwen.clear()
                            break
                    time.sleep(3)
                if qwen:
                    break
                save(OUT/f"startup-{services.stamp}.json",dict(cfg,phase="retrying",at=rsi.now()))
                print(rsi.now(),"Retrying GPU selection",flush=True)
            time.sleep(15)
        endpoints=[f"http://127.0.0.1:{port}/v1/chat/completions" for p,port in qwen.values()]
        endpoints=(endpoints*3)[:3]
        args.qwen_endpoints=endpoints[:2]
        rows=entry.prepare(args,7,DIGEST)
        assert len(rows)==len({r["case"] for r in rows})==100 and rsi.check_bank(7)==DIGEST
        base=OUT/"supervisor0"
        dest=OUT/"supervisor2"
        dest.mkdir(exist_ok=True)
        config=read(base/"config.json")
        for name in config["prompts"].values():
            shutil.copyfile(base/name,dest/name)
        if not (dest/"source").exists():
            (dest/"source").symlink_to(services.rt/"source")
        save(dest/"config.json",dict(config,endpoint=endpoints[2]))
        os.environ["RECOVERY_API_KEY"]=key
        slots=rsi.queue.gpu_pools(stack,navigation_devices=nav,recovery_devices=rec,
                                  max_recovery=3,min_navigation_mib=18000)
        ready=Future()
        ready.set_result(None)
        cfg.update(phase="running",endpoints=endpoints,slots=[{k:v for k,v in s.items() if k!="pool"} for s in slots])
        save(OUT/"launch.json",cfg)
        print(rsi.now(),"Starting shared queue",cfg["slots"],flush=True)
        state=rsi.queue.run_round(8,rows,[],slots,total_rounds=8,execute=rsi.terra.execute,memory_future=ready)
        if state["current"]["scored"]!=100 or rsi.check_bank(7)!=DIGEST:
            raise RuntimeError("Incomplete or modified bank")
        save(OUT/"status.json",dict(state,phase="completed",policy=rsi.POLICY))
        save(OUT/"launch.json",dict(cfg,phase="completed",end=rsi.now()))


if __name__=="__main__":
    signal.signal(signal.SIGTERM,signal.default_int_handler)
    try:
        run()
    except BaseException:
        save(OUT/f"failed-{services.stamp}.json",dict(at=rsi.now(),error=traceback.format_exc()))
        if (OUT/"status.json").exists():
            state=read(OUT/"status.json")
            if state.get("pid",os.getpid())==os.getpid():
                save(OUT/"status.json",dict(state,phase="failed",updated=rsi.now(),active=[]))
        raise
    finally:
        save(OUT/f"released-{services.stamp}.json",dict(at=rsi.now(),gpus=services.gpu_info()))
