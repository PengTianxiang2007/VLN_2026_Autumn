"""Complete the frozen 126 alarms with the exact Sol xhigh full-control worker."""
import fcntl
import getpass
import math
import os
from pathlib import Path
import re
import runpy
import shutil
import signal
import socket
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(ROOT), str(ROOT/"scripts")]
from experiments.agent_recovery.rxr_harness_v001.run_20261203_astra_paired_serial15_01 import run as paired
from core.paths import model_environment, model_python, model_root

OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
OLD = OUT.with_name("run_20261203_sol_xhigh_parallel15_01")
COHORT = OUT.with_name("run_20261203_codex_astra_tool_v2_xhigh_low126_02")
RESIDENT = OUT.with_name("run_20261203_sol_handoff_r500_02")
LIMIT, GPU = 30, 1
read, save, digest = paired.read, paired.save, paired.digest
RUN = Path(__file__).resolve()


def verify(case, result, manifest):
    expected = manifest["cases"][case]
    if (result["case"], result["episode_id"], result["seed"], result["original"]) != (
            case, expected["episode_id"], manifest["seed"], expected["baseline"]):
        raise ValueError(f"Score mismatch: {case}")
    if result["success"] not in (0, 1) or not math.isfinite(result["spl"]):
        raise ValueError(f"Invalid metrics: {case}")


def prepare():
    cohort, old = read(COHORT/"manifest.json"), read(OLD/"manifest.json")
    scores = read(OLD/"summary.json")["results"]
    cases = cohort["cases"]
    assert len(cases) == len({r["episode_id"] for r in cases.values()}) == 126
    assert (old["seed"],old["budget"],old["model"],old["effort"]) == (cohort["seed"],cohort["budget"],"gpt-6.2-sol","xhigh")
    assert set(scores) == set(old["cases"]) and len(scores) == 15
    for c,r in scores.items():
        assert cases[c] == old["cases"][c]
        verify(c,r,cohort)
    OUT.mkdir()
    shutil.copytree(OLD/"source/harness", OUT/"source/harness",ignore=shutil.ignore_patterns("__pycache__"))
    for name,sha in old["source_sha256"].items():
        assert digest(OUT/"source/harness"/name) == sha
    assert digest(model_root("streamvln")/"config/vln_rxr.yaml")==old["source_sha256"]["vln_rxr.yaml"]
    shutil.copytree(COHORT/"inputs", OUT/"inputs")
    for c,row in cases.items():
        for name,sha in row["sha256"].items():
            assert digest(OUT/"inputs"/c/name)==sha
    cpus=sorted(os.sched_getaffinity(0))[4:]
    assert len(cpus)>=2*LIMIT
    shutil.copyfile(RUN,OUT/"queue.py.snapshot")
    manifest=dict(model=old["model"],effort=old["effort"],endpoint=old["harness_endpoint"],
                  seed=old["seed"],budget=old["budget"],gpu=GPU,max_concurrent=LIMIT,
                  cpu_pairs=[cpus[i:i+2] for i in range(0,2*LIMIT,2)], cases=cases,
                  input_manifest=str(COHORT/"manifest.json"),reuse_source=str(OLD/"summary.json"),
                  reused=list(scores),todo=[c for c in cases if c not in scores],source_sha256=old["source_sha256"],
                  git=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
                  launcher_sha256=digest(RUN),utc=paired.utc(),host=socket.gethostname())
    save(HERE/"selection.json",manifest)
    save(OUT/"manifest.json",manifest)


def assign_simulator_gpu():
    """Balance new cases across the authorized GPUs, including pending contexts."""
    assignment = OUT/"gpu_assignments.json"
    with (OUT/"assignment.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        previous = read(assignment) if assignment.exists() else {}
        live = {}
        def ours(pid):
            try:
                args = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
                return os.fsencode(RUN) in args and b"worker" in args
            except FileNotFoundError:
                return False
        for pid, gpu in previous.items():
            if ours(pid):
                live[pid] = gpu
        starting = 0
        for pid in live:
            try:
                args = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
                dest = Path(os.fsdecode(args[args.index(b"worker")+2]))
                starting += int(not (dest/"placement.json").is_file())
            except (FileNotFoundError, IndexError, ValueError):
                pass
        if memory_available_mib() < 4096 + (starting + 1)*2560:
            return None
        candidates = []
        for gpu in (0, 1):
            table = subprocess.check_output(["nvidia-smi", "-i", str(gpu)], text=True, timeout=15)
            pids = set(re.findall(r"^\|\s*\d+\s+\S+\s+\S+\s+(\d+)\s+[CG+]+\s+", table, re.M))
            memory = re.search(r"(\d+)MiB\s*/\s*(\d+)MiB", table)
            if not memory or any(not ours(pid) for pid in pids):
                continue
            leased = {pid for pid, device in live.items() if device == gpu}
            free = int(memory[2])-int(memory[1])-1400*len(leased-pids)
            if free >= 2936:
                candidates.append((len(leased|pids), -free, gpu))
        if not candidates:
            return None
        gpu = min(candidates)[2]
        live[str(os.getpid())] = gpu
        save(assignment, live)
        return gpu


def worker(case, dest, slot):
    # Both supervisors may request the same attempt. Only its lock owner navigates.
    with (dest.parent / (dest.name + ".lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if (dest/"result.json").is_file() and (dest/"timing.json").is_file():
            return
        if dest.exists():
            raise RuntimeError(f"Attempt already closed or interrupted: {dest}")
        run_worker(case, dest, slot)


def run_worker(case, dest, slot):
    import core
    pairs = read(OUT/"manifest.json")["cpu_pairs"]
    if slot < len(pairs):
        cpus = pairs[slot]
    else:
        available = sorted(os.sched_getaffinity(0))
        extra = sorted(set(available) - {cpu for pair in pairs for cpu in pair}) or available
        cpus = [extra[(slot-len(pairs)) % len(extra)]]
    os.sched_setaffinity(0, cpus)
    os.environ["RECOVERY_API_KEY"]=sys.stdin.readline().strip()
    runtime=OUT/"source/harness"
    core.__path__.insert(0,str(runtime))
    retry_transport = OUT/"source/transport_long_write"
    if dest.name != "attempt_01" and retry_transport.is_dir():
        core.__path__.insert(0,str(retry_transport))
    manifest=read(OUT/"manifest.json")
    gpu = manifest["gpu"]
    if (OUT/"dual_gpu.json").is_file():
        while True:
            gpu = assign_simulator_gpu()
            if gpu is not None:
                break
            time.sleep(3)
    runner=runtime/paired.RUNNER
    sys.argv=[str(runner),"--worker","--case",str(OUT/"inputs"/case),"--output",str(dest),
              "--gpu",str(gpu),"--model",manifest["model"],"--effort",manifest["effort"],
              "--responses-endpoint",manifest["endpoint"]]
    start=time.monotonic()
    runpy.run_path(str(runner),run_name="__main__")
    elapsed=((dest/"result.json").stat().st_mtime_ns-(dest/"placement.json").stat().st_mtime_ns)/1e9
    save(dest/"timing.json",dict(recovery_s=elapsed,worker_wall_s=time.monotonic()-start))


def memory_available_mib():
    meminfo=Path("/proc/meminfo").read_text()
    available=int(re.search(r"^MemAvailable:\s+(\d+)",meminfo,re.M)[1])//1024
    group=Path("/sys/fs/cgroup/memory")
    if (group/"memory.stat").is_file():
        stats=dict(line.split() for line in (group/"memory.stat").read_text().splitlines())
        limit=int((group/"memory.limit_in_bytes").read_text())
        used=int((group/"memory.usage_in_bytes").read_text())
        available=min(available,(limit-used+int(stats["total_inactive_file"]))//1048576)
    return available


def slots(active):
    table=subprocess.check_output(["nvidia-smi","-i",str(GPU)],text=True,timeout=15)
    mem=re.search(r"(\d+)MiB\s*/\s*(\d+)MiB",table)
    if not mem:
        raise RuntimeError("Unreadable GPU usage")
    processes={int(n) for n in re.findall(r"^\|\s*1\s+\S+\s+\S+\s+(\d+)\s+[CG+]+\s+",table,re.M)}
    own={item[0].pid for item in active.values()}
    retained=read(RESIDENT/"resident.json")["pid"]
    args=Path(f"/proc/{retained}/cmdline")
    allowed={retained} if args.exists() and str(RESIDENT).encode() in args.read_bytes().split(b"\0") else set()
    if processes-own-allowed:
        return []
    # Reserve pending allocations even before the workers have reached Habitat.
    loading=sum(not (d/"placement.json").exists() for _,d,_ in active.values())
    free_gpu=min(int(mem[2])-int(mem[1]), int(subprocess.check_output(
        ["nvidia-smi","-i",str(GPU),"--query-gpu=memory.free","--format=csv,noheader,nounits"],text=True).strip()))
    capacity=min((free_gpu-1536)//1400-loading,(memory_available_mib()-6144)//3072-loading)
    used={item[2] for item in active.values()}
    return sorted(set(range(LIMIT))-used)[:max(0,capacity)]


def supervise(key):
    signal.signal(signal.SIGTERM,paired.terminate)
    manifest=read(OUT/"manifest.json")
    scores=dict(read(Path(manifest["reuse_source"]))["results"])
    pending=[]
    skipped={}
    for c in manifest["todo"]:
        attempts=sorted((OUT/"xhigh"/c).glob("attempt_*"))
        attempts_with_score=[d for d in attempts if (d/"result.json").is_file()]
        if attempts_with_score:
            d=attempts_with_score[-1]
            row=read(d/"result.json");verify(c,row,manifest)
            scores[c]=dict(row,attempt=int(d.name.split("_")[-1]))
        elif len(attempts)<2:
            pending.append((c,len(attempts)+1))
        else:
            skipped[c]=str(attempts[-1])
    active={}
    env=model_environment("streamvln")
    env.pop("CUDA_VISIBLE_DEVICES",None)
    env.update(CUDA_DEVICE_ORDER="PCI_BUS_ID",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1")

    def status(phase):
        summary=dict(phase=phase,utc=paired.utc(),supervisor=os.getpid(),target=126,max_concurrent=LIMIT,
                     reused=manifest["reused"],queued=len(pending),active={c:dict(pid=p.pid,slot=i,path=str(d.relative_to(OUT))) for c,(p,d,i) in active.items()},
                     technical_skips=skipped,current=paired.metrics(scores.values()),
                     original=paired.metrics(r["original"] for r in scores.values()),results=scores)
        save(OUT/"status.json",summary)
        return summary

    # Other project launchers use the same host-local GPU lock.
    with (OUT/"queue.lock").open("a") as lock, open("/tmp/vln_2026_gpu_1.lock","a") as gpu_lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        status("waiting_for_gpu")
        fcntl.flock(gpu_lock,fcntl.LOCK_EX)
        try:
            while pending or active:
                for c,(proc,d,slot) in list(active.items()):
                    code=proc.poll()
                    if code is None:
                        continue
                    del active[c]
                    attempt=int(d.name.split("_")[-1])
                    if code==0 and (d/"result.json").exists():
                        r=read(d/"result.json"); verify(c,r,manifest)
                        scores[c]=dict(r,attempt=attempt,timing=read(d/"timing.json"))
                        save(d.parent/"score.json",scores[c])
                    else:
                        error=d/"error.json"
                        if error.exists() and any(v in error.read_text() for v in ("Responses HTTP 401","Responses HTTP 403")):
                            raise RuntimeError(f"Authentication failure at {c}; remaining queue preserved")
                        if attempt<2:
                            pending.append((c,attempt+1))
                        else:
                            skipped[c]=str(d.relative_to(OUT))
                for slot in slots(active) if pending and len(active)<LIMIT else []:
                    if not pending:
                        break
                    c,attempt=pending.pop(0)
                    d=OUT/"xhigh"/c/f"attempt_{attempt:02d}"; d.parent.mkdir(parents=True,exist_ok=True)
                    with (d.parent/f"worker_{attempt:02d}.log").open("ab") as log:
                        proc=subprocess.Popen([str(model_python("streamvln")),"-Bu",str(RUN),"worker",c,str(d),str(slot)],
                            cwd=model_root("streamvln"),env=env,stdin=subprocess.PIPE,stdout=log,stderr=log)
                    active[c]=(proc,d,slot)
                    proc.stdin.write((key+"\n").encode());proc.stdin.close()
                if pending or active:
                    status("running" if active else "waiting_for_capacity")
                    time.sleep(6)
            final=status("completed_with_skips" if skipped else "completed")
            save(OUT/"summary.json",final);save(HERE/"summary.json",final)
            with (HERE/"README.md").open("a") as report:
                for k,label in (("current","Sol 完全接管"),("original","同 seed 原版")):
                    s=final[k]
                    report.write(f'\n{label} SR {s["successes"]}/{s["scored"]}（{s["sr"]:.2%}），平均 SPL {s["mean_spl"]:.4f}。\n')
                report.write(f"\n技术跳过 {len(skipped)} 条。[逐例摘要](summary.json)。\n")
        except BaseException:
            status("interrupted")
            raise
        finally:
            for p,_,_ in active.values():
                if p.poll() is None:p.terminate()
            for p,_,_ in active.values():p.wait()


def submit(resume=False):
    key=getpass.getpass("Recovery endpoint API key: ")
    if not key:
        raise ValueError("Missing endpoint credential")
    if not resume:prepare()
    with (OUT/"supervisor.log").open("ab") as log:
        proc=subprocess.Popen([sys.executable,"-Bu",str(RUN),"supervise"],cwd=ROOT,stdin=subprocess.PIPE,
                              stdout=log,stderr=log,start_new_session=True)
    proc.stdin.write((key+"\n").encode());proc.stdin.close()
    print("Supervisor",proc.pid,flush=True)


if __name__=="__main__":
    cmd=sys.argv[1]
    if cmd=="worker":worker(sys.argv[2],Path(sys.argv[3]),int(sys.argv[4]))
    elif cmd=="supervise":supervise(sys.stdin.readline().strip())
    elif cmd in ("submit","resume"):submit(cmd=="resume")
