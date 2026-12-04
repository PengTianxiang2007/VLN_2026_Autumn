"""Dispatch all still-unstarted cases while the original queue finishes its live attempts."""
import getpass
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import fcntl
from run import OUT, HERE, RUN, model_environment, model_python, model_root, read, save, verify, paired


def live_workers():
    live = {}
    for p in Path("/proc").iterdir():
        if not p.name.isdigit():
            continue
        try:
            fields = (p/"cmdline").read_bytes().split(b"\0")
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
        if os.fsencode(RUN) in fields and b"worker" in fields:
            i = fields.index(b"worker")
            case, dest = os.fsdecode(fields[i+1]), Path(os.fsdecode(fields[i+2]))
            live.setdefault(case, []).append((int(p.name), dest))
    return live


def supervise(key):
    m = read(OUT/"manifest.json")
    old = read(OUT/"status.json")
    workers = live_workers()
    todo = [c for c in m["todo"] if c not in old["results"] and c not in workers
            and not list((OUT/"xhigh"/c).glob("attempt_*"))]
    env = model_environment("streamvln")
    env.pop("CUDA_VISIBLE_DEVICES", None)
    env.update(CUDA_DEVICE_ORDER="PCI_BUS_ID", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    extra = []
    for i,c in enumerate(todo):
        dest = OUT/"xhigh"/c/"attempt_01"
        dest.parent.mkdir(parents=True, exist_ok=True)
        with (dest.parent/"parallel_worker_01.log").open("ab") as log:
            proc = subprocess.Popen([str(model_python("streamvln")), "-Bu", str(RUN), "worker", c,
                                     str(dest), str(len(m["cpu_pairs"])+i)], cwd=model_root("streamvln"),
                                    env=env, stdin=subprocess.PIPE, stdout=log, stderr=log)
        proc.stdin.write((key+"\n").encode());proc.stdin.close()
        extra.append(proc)
    save(OUT/"parallel_submission.json", dict(utc=paired.utc(), submitted=todo, existing=list(workers),
         supervisor=os.getpid(), original_supervisor=old["supervisor"], concurrency_limit=None))
    # status.json remains the original supervisor's ledger. Publish a combined view until it finalizes.
    while True:
        old = read(OUT/"status.json")
        scores = dict(old["results"])
        live = live_workers()
        active = {}; devices = {}; admitted = 0; placed = 0
        leases = read(OUT/"gpu_assignments.json") if (OUT/"gpu_assignments.json").is_file() else {}
        for c in m["todo"]:
            if c in scores:
                continue
            parent = OUT/"xhigh"/c
            complete = sorted(parent.glob("attempt_*/timing.json"))
            if complete:
                dest = complete[-1].parent
                result = read(dest/"result.json")
                verify(c,result,m)
                scores[c] = dict(result,attempt=int(dest.name.split("_")[-1]),timing=read(complete[-1]))
            elif c in live:
                pids = live[c]
                gpu = None; is_placed = False
                for pid,dest in pids:
                    if (dest/"manifest.json").is_file():
                        gpu = read(dest/"manifest.json")["gpu"]
                    elif str(pid) in leases:
                        gpu = leases[str(pid)]
                    is_placed |= (dest/"placement.json").is_file()
                active[c]=dict(pids=[p for p,_ in pids],gpu=gpu,placed=is_placed)
                if gpu is not None:
                    admitted += 1
                    devices[gpu]=devices.get(gpu,0)+1
                placed += int(is_placed)
        skipped = {c:d for c,d in old["technical_skips"].items() if c not in scores and c not in active}
        state=dict(phase=old["phase"],utc=paired.utc(),supervisor=os.getpid(),target=len(m["cases"]),
             concurrency_limit=None,queued=len(m["cases"])-len(scores)-len(skipped)-len(active),active=active,
             gpu_assigned=admitted,placed=placed,gpus=devices,technical_skips=skipped,
             current=paired.metrics(scores.values()),original=paired.metrics(r['original'] for r in scores.values()),
             reused=m["reused"],results=scores)
        save(OUT/"parallel_status.json",state)
        for proc in extra:
            proc.poll()
        if old["phase"] in ("completed","completed_with_skips"):
            break
        time.sleep(7)


def retry_workers(key):
    # Legacy retries and supplemental retries share the same attempt lock.
    m = read(OUT/"manifest.json")
    env = model_environment("streamvln")
    env.pop("CUDA_VISIBLE_DEVICES", None)
    env.update(CUDA_DEVICE_ORDER="PCI_BUS_ID", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    launched = {}
    while True:
        live = live_workers()
        old = read(OUT/"status.json")
        for index,c in enumerate(m["todo"]):
            if c in launched or c in live or c in old["results"]:
                continue
            directory = OUT/"xhigh"/c
            first = directory/"attempt_01"
            second = directory/"attempt_02"
            if not first.exists() or (first/"result.json").exists() or second.exists():
                continue
            with (directory/"parallel_worker_02.log").open("ab") as log:
                proc = subprocess.Popen([str(model_python("streamvln")),"-Bu",str(RUN),"worker",c,str(second),
                                         str(len(m["cpu_pairs"])+index)], cwd=model_root("streamvln"),
                                        env=env,stdin=subprocess.PIPE,stdout=log,stderr=log)
            proc.stdin.write((key+"\n").encode());proc.stdin.close()
            launched[c] = proc
        for proc in launched.values():
            proc.poll()
        if old["phase"] in ("completed", "completed_with_skips", "interrupted"):
            break
        time.sleep(7)


if __name__=="__main__":
    mode=sys.argv[-1]
    if mode=="retry_supervise":
        with (OUT/"parallel_retries.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            retry_workers(sys.stdin.readline().strip())
    elif mode=="supervise":
        with (OUT/"parallel.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            supervise(sys.stdin.readline().strip())
    else:
        key=getpass.getpass("Recovery endpoint API key: ")
        if not key: raise ValueError("Missing endpoint credential")
        with (OUT/"parallel.log").open("ab") as log:
            proc=subprocess.Popen([sys.executable,"-Bu",str(Path(__file__).resolve()),"retry_supervise" if mode=="retries" else "supervise"],
                                  stdin=subprocess.PIPE,stdout=log,stderr=log,start_new_session=True)
        proc.stdin.write((key+"\n").encode());proc.stdin.close()
        print("Parallel dispatcher",proc.pid)
