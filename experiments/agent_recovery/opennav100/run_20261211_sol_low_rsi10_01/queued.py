"""Queue independent recovery interventions and native navigation segments."""
from collections import deque
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
import fcntl
import multiprocessing
import os
import shutil
import subprocess
import sys
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import (BASE, BINARY, EFFORT, MODEL, ONLINE, OUT, ROOT, bank_hash, control,
                 evolve, finalize, load_policy, metrics, model_environment, now, read, save, verify, version)
from core import rxr_handoff as handoff

POLICY = None
GPU = None
BACKBONE = "streamvln"
RESPONSES_ENDPOINT = None


def initialize(slot, gpu, uuid, navigation):
    global POLICY, GPU
    GPU = gpu
    env = model_environment(BACKBONE,gpu)
    env.update(CUDA_VISIBLE_DEVICES=uuid, CUDA_DEVICE_ORDER="PCI_BUS_ID",OMP_NUM_THREADS="1",
               OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",TOKENIZERS_PARALLELISM="false")
    os.environ.update(env)
    sys.path.extend(env["PYTHONPATH"].split(os.pathsep))
    from core.paths import model_root
    os.chdir(ONLINE if BACKBONE == "streamvln" else model_root(BACKBONE))
    log = os.open(OUT/f"pool-{slot}.log",os.O_CREAT|os.O_APPEND|os.O_WRONLY,0o600)
    os.dup2(log,1)
    os.dup2(log,2)
    os.close(log)
    if navigation:
        if BACKBONE == "asenavln":
            from backbone.asenavln.rsi import load_agent
            POLICY = load_agent()
        else:
            POLICY = load_policy(0,100)


def next_intervention(robot, attempt, work, index, instruction):
    folder = attempt/f"intervention_{index:02d}"
    folder.mkdir()
    if index==1:
        origin, checkpoints = 0, robot.checkpoints
    else:
        previous = index-1
        origin = read(attempt/f"intervention_{previous:02d}/handoff.json")["global_frame"]
        checkpoints = read(attempt/f"{BACKBONE}_{previous:02d}/alarm.json")
    view = handoff.SegmentView(robot,origin,checkpoints)
    save(folder/"checkpoints.json",checkpoints)
    prompt = handoff.PROMPT.format(instruction=instruction,frame=view.frame,budget=view.remaining)
    control(view,prompt,folder,work)
    if view.next_instruction:
        save(folder/"handoff.json",dict(global_frame=robot.frame,remaining_instruction=view.next_instruction,
                                        remaining_movements=robot.remaining))
        return "navigation",index,view.next_instruction


def perform(task, row, cfg_lane):
    import run_rxr_recovery_harness as harness
    attempt = Path(task["attempt"])
    role,index,instruction = task["role"],task["index"],task["instruction"]
    first = role=="recovery" and index==1
    config = OUT/f"supervisor{cfg_lane}/config.json"
    result = None

    def stage(robot):
        nonlocal result
        handoff.setup_supervision(attempt,config,snapshot_sources=first,backbone=BACKBONE)
        if role=="recovery":
            result = next_intervention(robot,attempt,attempt/"workspace",index,instruction)
        else:
            folder = attempt/f"{BACKBONE}_{index:02d}"
            folder.mkdir()
            alarm = handoff.follow(robot,POLICY,instruction,folder,config,index<handoff.MAX_INTERVENTIONS,100)
            if alarm is not None:
                result = "recovery",index+1,instruction
        if result is None:
            return sum(read(p)["calls"] for p in attempt.glob("intervention_*/completed.json"))

    args = SimpleNamespace(case=Path(task.get("input_dir",OUT/"inputs"/row["case"])),output=attempt,gpu=GPU,model=MODEL,effort=EFFORT,
                           responses_endpoint=RESPONSES_ENDPOINT,codex_launcher=None if RESPONSES_ENDPOINT else str(BINARY),handoff_supervision=config,
                           resume_stage=not first,stage_handler=stage)
    save(attempt/"stage.json",dict(task,phase="active",pid=os.getpid(),gpu=GPU,at=now()))
    harness.run(args,None)
    if result is None:
        finalize(attempt.parent,attempt,row)
        return None
    role,index,instruction = result
    new = dict(task,role=role,index=index,instruction=instruction,ready=time.time())
    save(attempt/"stage.json",dict(new,phase="queued"))
    return new


def new_task(rd,row,bank):
    folder=rd/row["case"]
    folder.mkdir(parents=True,exist_ok=True)
    attempts=sorted(folder.glob("attempt_*"))
    for attempt in reversed(attempts):
        if (attempt/"result.json").is_file():
            finalize(folder,attempt,row)
            return None
    if attempts:
        last=attempts[-1]
        if (last/"stage.json").is_file() and not (last/"error.json").exists():
            state=read(last/"stage.json")
            if state.pop("phase")=="queued":
                return state
        if not any((last/name).exists() for name in ("error.json","interrupted.json")):
            save(last/"interrupted.json",dict(at=now(),reason="Previous worker ended before scoring"))
    attempt=folder/f"attempt_{len(attempts)+1:03d}"
    if bank is None:
        attempt.mkdir()
    else:
        shutil.copytree(bank/"files",attempt/"workspace")
    if "instruction" in row:
        instruction,role,index=row["instruction"],"navigation",0
    else:
        plan=read(OUT/"inputs"/row["case"]/"plan.json")
        instruction=read(Path(plan["task"]["capture"])/"episode.json")["instruction"]
        role,index="recovery",1
    task=dict(case=row["case"],attempt=str(attempt),role=role,index=index,instruction=instruction,ready=time.time())
    save(attempt/"stage.json",dict(task,phase="queued"))
    return task


def gpu_pools(stack, *, navigation_devices=None, recovery_devices=None, max_recovery=20, min_navigation_mib=22000):
    if not 1 <= max_recovery <= 20:
        raise ValueError("Expected 1 to 20 recovery workers")
    data=subprocess.check_output(["nvidia-smi","--query-gpu=index,uuid,memory.free","--format=csv,noheader,nounits"],text=True)
    cards={int(i):(u,int(f)) for i,u,f in (line.split(", ") for line in data.splitlines())}
    nav_gpus=[]
    candidates = navigation_devices if navigation_devices is not None else sorted(
        cards, key=lambda g: (g in (2,0),cards[g][1]), reverse=True)
    required = len(navigation_devices) if navigation_devices is not None else 2
    if not required or len(set(candidates)) != len(candidates):
        raise ValueError("Navigation devices must be nonempty and distinct")
    for gpu in candidates:
        if cards[gpu][1]<min_navigation_mib:continue
        lock=stack.enter_context(open(f"/tmp/vln_2026_gpu_{gpu}.lock","a"))
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:continue
        nav_gpus.append(gpu)
        if len(nav_gpus)==required:break
    if len(nav_gpus)!=required:raise RuntimeError(f"Could not reserve {required} navigation GPUs")
    # Recovery actors load the simulator only. Reserve headroom for already-resident models.
    available={g:free-3000 for g,(u,free) in cards.items() if g not in nav_gpus
               and (recovery_devices is None or g in recovery_devices)}
    if not available:raise RuntimeError("No recovery devices available")
    rec_gpus=[]
    for _ in range(max_recovery):
        gpu=max(available,key=available.get)
        if available[gpu]<1800:break
        rec_gpus.append(gpu)
        available[gpu]-=2400
    if not rec_gpus:raise RuntimeError("No simulator GPU capacity")
    slots=[]
    for i,gpu in enumerate(nav_gpus+rec_gpus):
        nav=i<len(nav_gpus)
        pool=stack.enter_context(ProcessPoolExecutor(max_workers=1,mp_context=multiprocessing.get_context("spawn"),
                      initializer=initialize,initargs=(i,gpu,cards[gpu][0],nav)))
        slots.append(dict(id=i,gpu=gpu,role="navigation" if nav else "recovery",pool=pool))
    return slots


def run_round(number, rows, unchanged, slots, *, total_rounds=10, execute=perform, can_dispatch=None, memory_future=None):
    rd=OUT/f"round_{number}"
    bank=version(number-1)
    delayed = memory_future is not None
    if not delayed:
        assert bank_hash(bank/"files")==read(bank/"revision.json")["sha256"]
    input_bank = None if delayed else bank
    by_case={row["case"]:row for row in rows}
    tasks=[]
    for row in rows:
        score=rd/row["case"]/"score.json"
        if score.is_file():
            verify(row,read(score))
        else:
            task=new_task(rd,row,input_bank)
            if task:tasks.append(task)
    queues={role:deque(sorted((t for t in tasks if t["role"]==role),key=lambda t:t["ready"]))
            for role in ("recovery","navigation")}
    # When resuming, prioritize already handed-back legs as in the live queue.
    if "instruction" in rows[0]:
        queues["navigation"]=deque(sorted(queues["navigation"],key=lambda t:(t["index"]==0,t["ready"])))
    navigation_count=sum(s["role"]=="navigation" for s in slots)
    running={}
    failures={}
    while True:
        if memory_future is not None and memory_future.done():
            memory_future.result()
            if bank_hash(bank/"files") != read(bank/"revision.json")["sha256"]:
                raise RuntimeError("Memory publication hash mismatch")
            memory_future = None
        busy={s["id"] for s,t in running.values()}
        for s in slots:
            if memory_future is not None and s["role"]=="recovery":
                continue
            q=queues[s["role"]]
            if q and s["id"] not in busy and (can_dispatch is None or can_dispatch(s["role"])):
                task=q.popleft()
                # Each persistent navigation worker owns one supervisor endpoint.
                lane=s["id"] if s["role"]=="navigation" else task.get("supervisor",s["id"]%navigation_count)
                task=dict(task,supervisor=lane)
                f=s["pool"].submit(execute,task,by_case[task["case"]],lane)
                running[f]=s,task
        scored=[read(p) for p in rd.glob("*/score.json")]
        state=dict(round=number,rounds=total_rounds,bank=bank.name,phase="running",updated=now(),
                   limits=dict(recovery=sum(s["role"]=="recovery" for s in slots),navigation=navigation_count),
                   active=[dict(case=t["case"],stage=t["role"],intervention=t["index"],slot=s["id"],gpu=s["gpu"],supervisor=t["supervisor"])
                           for s,t in running.values()],queued={k:[t["case"] for t in v] for k,v in queues.items()},
                   current=metrics(scored),original=metrics(r["original"] for r in scored))
        state["memory_ready"] = memory_future is None
        save(OUT/"status.json",state)
        if not running:
            if any(queues.values()) or memory_future is not None:
                time.sleep(2)
                continue
            assert len(scored)==len(rows)
            state.update(phase="round_complete",full100=metrics(scored+unchanged))
            save(rd/"summary.json",state)
            return state
        completed,_=wait(running,timeout=3,return_when=FIRST_COMPLETED)
        returned=[]
        for f in completed:
            s,t=running.pop(f)
            try:
                following=f.result()
                if following:returned.append(following)
            except Exception:
                details=traceback.format_exc()
                save(Path(t["attempt"])/"error.json",dict(at=now(),reason=details))
                print(details,flush=True)
                failures[t["case"]]=failures.get(t["case"],0)+1
                if failures[t["case"]]>3:raise
                retry=new_task(rd,by_case[t["case"]],input_bank)
                if retry:returned.append(retry)
        for t in sorted(returned,key=lambda t:t["ready"]):
            queues[t["role"]].append(t)
        if "instruction" in rows[0]:
            queues["navigation"]=deque(sorted(queues["navigation"],key=lambda t:(t["index"]==0,t["ready"])))


def main():
    while not (OUT/"legacy_drained").exists():
        time.sleep(2)
    with ExitStack() as stack:
        lock=stack.enter_context((OUT/"queue.lock").open("a"))
        fcntl.flock(lock,fcntl.LOCK_EX)
        cohort=read(OUT/"cohort.json")
        slots=gpu_pools(stack)
        for n in range(1,11):
            if n<10 and (version(n)/"revision.json").is_file() and (OUT/f"round_{n}"/"summary.json").is_file():
                continue
            state=run_round(n,cohort["cases"],cohort["unchanged"],slots)
            if n<10:
                save(OUT/"status.json",dict(state,phase="updating_memory"))
                for retry in range(3):
                    try:
                        evolve(n,OUT/f"round_{n}",cohort["cases"],model="gpt-6.2-astra",effort="xhigh")
                        break
                    except Exception:
                        if retry==2:raise
                        time.sleep(3)
        save(OUT/"status.json",dict(state,phase="completed_models_resident"))
        while True:time.sleep(60)


if __name__=="__main__":
    try:main()
    except Exception:
        save(OUT/"queue_error.json",dict(at=now(),reason=traceback.format_exc()))
        raise
