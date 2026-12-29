"""Select 20 verified W0 failures and run six fresh, barrier-synchronised RSI rounds."""
import fcntl
import os
import shutil
import signal
import subprocess
import sys
import time

from prepare import BASE, COHORT, HERE, OUT, ROOT, ROUNDS, digest, read, save

sys.path[:0] = [str(BASE/"envs/runtime/rxr-rsi-deps"), str(ROOT/"scripts"), str(ROOT)]
from core.paths import model_environment, model_root
from rounds import evolve, initial_bank, now, report, verify

PYTHON = BASE/"envs/streamvln/bin/python"
PLAN = read(HERE/"cohort_plan.json")
ROWS = PLAN["cases"]


def event(kind, **fields):
    import json
    with (OUT/"events.jsonl").open("a") as stream:
        stream.write(json.dumps(dict(at=now(),kind=kind,**fields))+"\n")


def capacity():
    data=subprocess.check_output(["nvidia-smi","--query-gpu=index,uuid,memory.free","--format=csv,noheader,nounits"],text=True)
    return {int(a):(b.strip(), int(c)) for a,b,c in (s.split(",") for s in data.splitlines())}


def prepare(case):
    if not (OUT/"input_hashes"/(case+".json")).is_file():
        with (OUT/"preparation.log").open("ab") as stream:
            subprocess.run([str(BASE/".config/modelscope/run"),str(PYTHON),"-Bu",str(HERE/"prepare_one.py"),case],
                           cwd=ROOT,stdout=stream,stderr=stream,check=True,timeout=1800)


def start(stage,case,gpu,uuid,slot):
    env=model_environment("streamvln",gpu)
    env.update(CUDA_VISIBLE_DEVICES=uuid,CUDA_DEVICE_ORDER="PCI_BUS_ID",
               PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True",
               PYTHONPATH=os.pathsep.join([str(BASE/"envs/runtime/rxr-rsi-deps"),str(ROOT/"scripts"),env["PYTHONPATH"]]))
    folder=OUT/stage/case
    folder.mkdir(parents=True,exist_ok=True)
    with (folder/"worker.log").open("ab") as log:
        p=subprocess.Popen([str(PYTHON),"-Bu",str(HERE/"worker.py"),stage,case,str(gpu),str(slot)],
                           cwd=model_root("streamvln"),env=env,stdin=subprocess.DEVNULL,
                           stdout=log,stderr=log,start_new_session=True)
    event("started",stage=stage,case=case,gpu=gpu,slot=slot,pid=p.pid)
    return p


def baseline_evidence():
    evidence={}
    for case in PLAN["historical_failures"]:
        path=ROOT/PLAN["source_W0"]/case/"score.json"
        score=read(path)
        verify(ROWS[case],score)
        if score["success"]!=0:raise ValueError("Historical W0 did not fail: "+case)
        evidence[case]=dict(path=str(path.relative_to(ROOT)),sha256=digest(path))
    return evidence


def screen_evidence():
    evidence=baseline_evidence()
    for c in PLAN["screen_order"]:
        p=OUT/"screen"/c/"score.json"
        if not p.is_file():break
        s=read(p)
        verify(ROWS[c],s)
        if s["success"]==0:
            evidence[c]=dict(path=str(p.relative_to(ROOT)),sha256=digest(p))
            if len(evidence)==COHORT:break
    return evidence


def execute(stage,order):
    rd=OUT/stage;rd.mkdir(exist_ok=True)
    active={}; blocked_gpu={}; last=None; bad_on_7=set()
    if stage!="screen":cases=[ROWS[c] for c in order]
    try:
        while True:
            for slot,(c,proc,gpu) in list(active.items()):
                rc=proc.poll()
                if rc is None:continue
                del active[slot]
                if rc or not (rd/c/"score.json").is_file():
                    errors=sorted((rd/c).glob("attempt_*/error.json"))
                    reason=read(errors[-1])["message"] if errors else f"Worker exited {rc}"
                    event("retry",stage=stage,case=c,gpu=gpu,error=reason[:1200])
                    if "out of memory" in reason.lower() and slot==1:
                        bad_on_7.add(c)
                        blocked_gpu[slot]=time.monotonic()+600
                    if len(errors)>=4:raise RuntimeError(f"{stage}/{c}: {reason}")
                else:event("scored",stage=stage,case=c,gpu=gpu)
            missing=[c for c in order if not (rd/c/"score.json").is_file()]
            visible={}
            for slot,(c,proc,gpu) in active.items():
                f=OUT/f"slot_{slot}.json"
                a=read(f) if f.is_file() else {}
                visible[f"{gpu}/lane{slot}"]=a if a.get("pid")==proc.pid else dict(case=c,stage=stage,gpu=gpu,slot=slot,pid=proc.pid,phase="starting")
            state=(tuple(missing),str(visible))
            if stage=="screen":
                evidence=screen_evidence()
                screen=dict(phase="screening",updated=now(),target=COHORT,confirmed=len(evidence),
                            confirmed_cases=list(evidence),screened_new=len(order)-len(missing),active=visible)
                if state!=last:save(OUT/"status.json",screen)
                if len(evidence)==COHORT and not active:return
                if not missing and not active:raise RuntimeError("Eligible pool exhausted before 20 W0 failures")
                # Do not dispatch more candidates than the number of missing failures.
                missing=missing[:COHORT-len(evidence)]
            else:
                if state!=last:report(rd,cases,"running",visible)
                if not missing and not active:return
            last=state
            busy={v[0] for v in active.values()}
            pending=[c for c in missing if c not in busy]
            if pending:
                cards=capacity()
                for slot in (0,1):
                    if slot in active or blocked_gpu.get(slot,0)>time.monotonic():continue
                    gpu = 5 if slot==0 else 7
                    if slot==1 and cards[7][1]<11000:
                        # Only colocate once GPU 5's first instance has loaded, so its
                        # actual model and simulator allocations are reflected in free VRAM.
                        primary=visible.get("5/lane0",{})
                        if primary.get("phase")!="running" or cards[5][1]<11500:continue
                        if not (rd/primary["case"]/primary["attempt"]/"placement.json").exists():continue
                        gpu=5
                    uuid,free=cards[gpu]
                    if free<11000:continue
                    if gpu==5 and slot==0 and any(v[2]==5 for v in active.values()):
                        second=visible.get("5/lane1",{})
                        if second.get("phase")!="running" or free<11500:continue
                        if not (rd/second["case"]/second["attempt"]/"placement.json").exists():continue
                    c=next((c for c in pending if slot==0 or c not in bad_on_7),None)
                    if c is None:continue
                    prepare(c)
                    active[slot]=(c,start(stage,c,gpu,uuid,slot),gpu)
                    pending.remove(c)
                    if not pending:break
            time.sleep(4)
    finally:
        for _,proc,_ in active.values():
            if proc.poll() is None:proc.terminate()
        for _,proc,_ in active.values():
            try:proc.wait(timeout=12)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()


def run():
    initial_bank()
    selection=HERE/"selection.json"
    if not selection.exists():
        execute("screen",PLAN["screen_order"])
        evidence=screen_evidence()
        if len(evidence)!=COHORT:raise ValueError("Unverified selection")
        save(selection,dict(cases=[ROWS[c] for c in sorted(evidence)],screening_evidence=evidence,
                            seed=100,rounds=ROUNDS,plan_sha256=digest(HERE/"cohort_plan.json")))
    cohort=read(selection);cases=cohort["cases"]
    if len({r["episode_id"] for r in cases})!=COHORT:raise ValueError("Invalid frozen cohort")
    for c,info in cohort["screening_evidence"].items():
        if digest(ROOT/info["path"])!=info["sha256"]:raise ValueError("Screening evidence changed: "+c)
    for n in range(1,ROUNDS+1):
        rd=OUT/f"round_{n}";execute(rd.name,[x["case"] for x in cases])
        if n<ROUNDS:
            report(rd,cases,"improving")
            for retry in range(3):
                try:evolve(n,rd,cases);break
                except RuntimeError as exc:
                    event("improver_retry",round=n,error=str(exc)[:900])
                    if retry==2:raise
                    time.sleep(10)
    report(rd,cases,"completed")
    event("completed",rounds=ROUNDS,scored=COHORT*ROUNDS)


if __name__=="__main__":
    signal.signal(signal.SIGTERM,lambda *_:sys.exit(143))
    with (OUT/"queue.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if not (OUT/"status.json").exists() or read(OUT/"status.json").get("phase")!="completed":
            try:run()
            except Exception as exc:
                last=read(OUT/"status.json") if (OUT/"status.json").exists() else {}
                save(OUT/"status.json",dict(last,phase="interrupted",updated=now(),error=str(exc)))
                event("interrupted",error=str(exc))
                raise
