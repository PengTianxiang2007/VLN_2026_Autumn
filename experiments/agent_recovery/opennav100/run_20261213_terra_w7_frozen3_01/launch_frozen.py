"""Start up to three local supervisors and run independent, fixed-memory evaluations."""
from contextlib import ExitStack
import fcntl
import getpass
import importlib.util
import os
import signal
import socket
import subprocess
import sys
import tarfile
import time
import traceback
from trial import BANK, DIGEST, HERE, OUT, ROOT, entry, rsi

rt = rsi.full.RT
spec = importlib.util.spec_from_file_location("local_qwen", rt/"launch.py")
launch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launch)
save, read = rsi.save, rsi.read
NAV = (2, 0, 1)
stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())


def gpu_info():
    result = subprocess.check_output(["nvidia-smi", "--query-gpu=index,memory.free,utilization.gpu",
                                     "--format=csv,noheader,nounits"], text=True)
    return {i:dict(free=free, util=util) for i,free,util in
            (map(int, line.split(",")) for line in result.strip().splitlines())}


def reserve(stack, gpu):
    lock = stack.enter_context(open(f"/tmp/vln_2026_gpu_{gpu}.lock","a"))
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)


def qwen(stack, gpu):
    folder = OUT / f"qwen_{gpu}"
    folder.mkdir(exist_ok=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port = sock.getsockname()[1]
    cmd = launch.service_command(port)
    for flag, value in [("--gpu-memory-utilization", "0.67"), ("--max-model-len", "16384"),
                        ("--limit-mm-per-prompt", '{"image":8,"video":0}')]:
        cmd[cmd.index(flag)+1] = value
    cmd += ["--kv-cache-memory-bytes", "1610612736"]
    env = dict(os.environ, CUDA_DEVICE_ORDER="PCI_BUS_ID", CUDA_VISIBLE_DEVICES=str(gpu), OMP_NUM_THREADS="4")
    env.pop("RECOVERY_API_KEY",None)
    shell = ["bash","-c",'source "$1"; shift; export PATH="$QWEN_VENV/bin:$PATH"; exec "$@"',
             "qwen", str(rt/"qwen.env")]
    proc = launch.spawn(stack, shell+cmd, env, rt, folder/f"{stamp}.log")
    save(folder/"service.json",dict(gpu=gpu,pid=proc.pid,port=port,started=rsi.now(),command=cmd))
    print(rsi.now(),"Qwen loading",gpu,proc.pid,port,flush=True)
    return proc,port


def snapshot():
    import codex_agent, recovery_memory, workspace, memory_bank, run_rxr_recovery_harness
    from core import rsi_harness, recovery_harness, recovery_responses, rxr_handoff
    modules = (entry,rsi,rsi.queue,rsi.full,rsi.terra,rsi.rounds,codex_agent,recovery_memory,workspace,
               memory_bank,run_rxr_recovery_harness,rsi_harness,recovery_harness,recovery_responses,rxr_handoff)
    paths = [entry.Path(m.__file__) for m in modules] + list(HERE.glob("*.py"))
    paths += [ROOT/"backbone/asenavln/rsi.py", ROOT/"backbone/asenavln/evaluation.py"]
    with tarfile.open(OUT/f"source-{stamp}.tar.gz","x:gz") as bundle:
        for path in paths:
            bundle.add(path,arcname=str(path.relative_to(ROOT)))
        bundle.add(rt/"launch.py",arcname="runtime/launch.py")


def stop_trial(proc):
    if proc.poll() is None:
        proc.terminate()
        proc.wait()


def main():
    if not read(entry.BASELINE/"validation.json")["passed"] or entry.validate_bank(BANK)!=(7,DIGEST):
        raise RuntimeError("Baseline or bank mismatch")
    key = getpass.getpass("Recovery API key: ") if sys.stdin.isatty() else sys.stdin.readline().strip()
    if not key:
        raise RuntimeError("No key")
    OUT.mkdir(parents=True,exist_ok=True)
    with ExitStack() as stack:
        lock = stack.enter_context((OUT/"frozen.lock").open("a"))
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        pending = [i for i in range(1,4) if not (OUT/f"trial_{i}/round_8/summary.json").is_file()]
        if not pending:
            return
        snapshot()
        info = gpu_info()
        for gpu in (4,6):
            reserve(stack,gpu)
        for i in pending:
            if info[NAV[i-1]]["free"] < 22000:
                raise RuntimeError("Insufficient navigation memory")
        hosts = []
        for gpu in (7,5,3):
            if info[gpu]["free"] >= 35000 and info[gpu]["util"] < 80:
                try:
                    reserve(stack,gpu)
                except BlockingIOError:
                    continue
                hosts.append(gpu)
                if len(hosts)==len(pending):
                    break
        if not hosts:
            raise RuntimeError("No Qwen capacity")
        config = dict(start=rsi.now(),pid=os.getpid(),git=subprocess.check_output(
            ["git","rev-parse","HEAD"],text=True).strip(),model="gpt-6.1-terra",effort="high",service_tier="default",
            bank=str(BANK),sha256=DIGEST,seed=100,improver=False,trials=3,limit=20,gpus=info,
            pending=pending,qwen=hosts,phase="loading",harness="responses")
        save(OUT/"launch.json",config)
        services = {gpu:qwen(stack,gpu) for gpu in hosts}
        deadline = time.monotonic()+720
        waiting=set(hosts)
        while waiting:
            for gpu in list(waiting):
                proc,port = services[gpu]
                if proc.poll() is not None or time.monotonic()>deadline:
                    raise RuntimeError(f"Qwen {gpu} failed to start")
                if launch.ready(port,"route53-qwen27b"):
                    waiting.remove(gpu)
                    print(rsi.now(),"Qwen ready",gpu,flush=True)
            if waiting:
                time.sleep(2)
        # Match the original simulator pool's per-slot allowance across all three queues.
        free = gpu_info()
        spare = {i:free[i]["free"]-3000 for i in (4,6)}
        caps = {i:max(0,(spare[i]+600)//2400) for i in spare}
        split = {4:0,6:0}
        for _ in range(6):
            g=max(spare,key=spare.get)
            if spare[g]<1800:
                break
            split[g]+=1
            spare[g]-=2400
        limits = [min(7,caps[6]-split[6]),min(7,caps[4]-split[4]),sum(split.values())]
        if min(limits)<1:
            raise RuntimeError("Insufficient simulator capacity")
        trials={}
        config.update(phase="running",workers={})
        for j,i in enumerate(pending):
            gpu=hosts[j%len(hosts)]
            endpoint=f"http://127.0.0.1:{services[gpu][1]}/v1/chat/completions"
            nav,sim,limit=NAV[i-1],(6,4,-1)[i-1],limits[i-1]
            cmd=[sys.executable,"-Bu",str(HERE/"trial.py"),str(i),endpoint,str(nav),str(sim),str(limit)]
            log=stack.enter_context((OUT/f"trial_{i}-{stamp}.log").open("xb"))
            p=subprocess.Popen(cmd,cwd=ROOT,stdin=subprocess.PIPE,stdout=log,stderr=log,start_new_session=True)
            stack.callback(stop_trial,p)
            p.stdin.write(key.encode()+b"\n")
            p.stdin.close()
            trials[i]=p
            config["workers"][i]=dict(pid=p.pid,navigation=nav,qwen=gpu,max_recovery=limit)
            save(OUT/"launch.json",config)
            print(rsi.now(),"Trial started",i,config["workers"][i],flush=True)
        del key
        failures=[]
        while trials:
            for i,p in list(trials.items()):
                if p.poll() is not None:
                    print(rsi.now(),"Trial ended",i,p.returncode,flush=True)
                    config["workers"][i].update(exit_code=p.returncode,end=rsi.now())
                    save(OUT/"launch.json",config)
                    if p.returncode!=0:
                        failures.append(i)
                    del trials[i]
            active={config["workers"][i]["qwen"] for i in trials}
            for gpu,(proc,port) in list(services.items()):
                if gpu not in active:
                    launch.stop(proc)
                    del services[gpu]
                elif proc.poll() is not None:
                    raise RuntimeError(f"Supervisor {gpu} exited")
            if trials:
                time.sleep(3)
        if failures:
            raise RuntimeError(f"Failed trials: {failures}")
        config.update(phase="completed",end=rsi.now())
        save(OUT/"launch.json",config)


if __name__=="__main__":
    signal.signal(signal.SIGTERM,signal.default_int_handler)
    try:
        main()
    except BaseException:
        save(OUT/f"failed-{stamp}.json",dict(at=rsi.now(),error=traceback.format_exc()))
        raise
    finally:
        save(OUT/f"released-{stamp}.json",dict(at=rsi.now(),gpus=gpu_info()))
