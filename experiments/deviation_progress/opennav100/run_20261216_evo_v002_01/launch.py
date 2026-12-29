"""Start local vLLM services only on authorized, available GPUs. No external calls."""
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT/"outputs"/HERE.relative_to(ROOT/"experiments")
sys.path.insert(0,str(ROOT))
from core.evo_recovery.service import local_server, terminate
CFG = json.loads((HERE/"config.json").read_bytes())
CARDS = CFG["gpus"]
assert set(CARDS) <= {0,4,5,6}


def now():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def save(path, obj):
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(obj,indent=2))
    tmp.replace(path)


def serve(card, folder):
    with local_server(card, CFG["model"], folder, kv_bytes=CFG["kv_bytes"], max_seqs=3,
                      startup_timeout=5400, eager_read=True) as endpoint:
        save(folder/"ready.json", dict(time=now(), endpoint=endpoint))
        limit = time.monotonic()+1200
        while not (OUT/"go").exists():
            if time.monotonic()>limit:
                raise TimeoutError("Replay is not prepared")
            time.sleep(2)
        while True:
            if (OUT/"halt").exists():
                return
            with subprocess.Popen([sys.executable,"-Bu",str(HERE/"replay.py"),str(card),endpoint,str(folder)]) as worker:
                try:
                    rc = worker.wait()
                finally:
                    if worker.poll() is None:
                        worker.terminate()
            if rc != 75:
                raise SystemExit(rc)
            time.sleep(3)


def gpu_state():
    free = subprocess.check_output(["nvidia-smi","--query-gpu=index,uuid,memory.free,utilization.gpu",
                                    "--format=csv,noheader,nounits"],text=True)
    busy = subprocess.check_output(["nvidia-smi","--query-compute-apps=gpu_uuid,pid",
                                    "--format=csv,noheader"],text=True)
    result = {}
    for line in free.splitlines():
        g, uid, mib, util = [p.strip() for p in line.split(",")]
        if int(g) in CARDS:
            pids = [v.split(",")[1].strip() for v in busy.splitlines() if v.startswith(uid)]
            result[int(g)] = dict(uuid=uid, free=int(mib), util=int(util), pids=pids)
    return result


def run():
    (OUT/"workers").mkdir(parents=True,exist_ok=True)
    lock = (OUT/"controller.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
    signal.signal(signal.SIGTERM, terminate)
    procs, failures, previous = {}, dict.fromkeys(CARDS,0), set()
    started = now()
    print(started,"controller",os.getpid(),flush=True)
    try:
        while not (OUT/"halt").exists():
            for gpu,(child,folder) in list(procs.items()):
                if child.poll() is None:
                    continue
                print(now(),gpu,"exit",child.returncode,flush=True)
                save(folder/"exit.json",dict(time=now(),rc=child.returncode))
                del procs[gpu]
                if child.returncode:
                    failures[gpu]+=1
            if (OUT/"all_claimed").exists() and not procs:
                break
            state = gpu_state()
            available = {g for g,v in state.items() if not v["pids"] and v["free"]>=CFG["min_mib"] and v["util"]<=10}
            if not (OUT/"all_claimed").exists():
                for g in sorted(previous & available):
                    if g in procs or failures[g]>=2:
                        continue
                    folder = OUT/"workers"/f"{now()}-gpu{g}"
                    folder.mkdir()
                    cmd = [sys.executable,"-Bu",str(HERE/"launch.py"),"serve",str(g),str(folder)]
                    with (folder/"worker.log").open("x") as f:
                        child = subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT)
                    procs[g]=(child,folder)
                    print(now(),"starting",g,child.pid,state[g],flush=True)
                    save(folder/"start.json",dict(gpu=g,pid=child.pid,**state[g]))
            previous = available
            save(OUT/"controller.json",dict(started=started,time=now(),devices=state,
                 processes={g:child.pid for g,(child,_) in procs.items()},failures=failures))
            if not procs and any(failures.values()) and all(failures[g]>=2 for g in available) and available:
                raise RuntimeError("All available services failed to start")
            time.sleep(8)
    finally:
        for child,_ in procs.values():
            if child.poll() is None:
                child.terminate()
        for child,_ in procs.values():
            child.wait()
    if (OUT/"go").exists():
        subprocess.run([sys.executable,"-Bu",str(HERE/"report.py")],check=True)
    print(now(),"finished",flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["serve"]:
        serve(int(sys.argv[2]), Path(sys.argv[3]))
    else:
        run()
