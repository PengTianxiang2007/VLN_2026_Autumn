"""Two persistent navigation workers, ten rounds on the 44 OpenNav100 alarms."""
import fcntl
import functools
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from types import SimpleNamespace
from urllib.request import build_opener, ProxyHandler

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BASE = ROOT.parents[2]
OLD = ROOT/"experiments/agent_recovery/rxr_harness_v001/run_20261211_codex_sol_low_handoff_w0fail20_rsi10_ext_01"
OUT = ROOT/"outputs"/HERE.relative_to(ROOT/"experiments")
ONLINE = ROOT/"outputs/deviation_progress/opennav100/run_20261211_online_01"
RT = BASE/"envs/runtime/rxr-online"
sys.path[:0] = [str(OLD),str(ROOT/"scripts"),str(ROOT),str(BASE/"envs/runtime/rxr-rsi-deps")]
import prepare as protocol
protocol.OUT, protocol.COHORT, protocol.ROUNDS = OUT, 44, 10
from prepare import read, save, alarm_checkpoints
from rounds import initial_bank, version, control, finalize, evolve, metrics, verify, bank_hash
from codex_agent import MODEL, EFFORT, BINARY, now
from core.paths import model_environment
from core.rxr_handoff import PROMPT, load_policy


def prepare():
    OUT.mkdir(parents=True,exist_ok=True)
    guidance = read(RT/"frozen-R500/checkpoings.json")["checkpoint_guidance"]
    cases, unchanged = [], []
    for lane in range(2):
        src = ONLINE/f"lane{lane}"
        cfg = OUT/f"supervisor{lane}"
        cfg.mkdir(exist_ok=True)
        for name in ["config.json",*read(src/"config.json")["prompts"].values()]:
            shutil.copyfile(src/name,cfg/name)
        if not (cfg/"source").exists():
            (cfg/"source").symlink_to(RT/"source")
        for line in (src/"result.json").read_text().splitlines():
            r = json.loads(line)
            capture = src/r["capture"]
            alarm = read(capture/"qwen_supervision/result.json")["first_alarm"]
            original = dict(success=r["success"],spl=r["spl"])
            eid = str(r["episode_id"])
            if alarm is None:
                unchanged.append(dict(episode_id=eid,**original))
                continue
            case = f"episode-{eid}"
            dest = OUT/"inputs"/case
            ck = alarm_checkpoints(capture,case,eid,alarm,guidance)
            save(dest/"checkpoings.json",ck)
            frame = alarm["robot_frame"]
            task = dict(case=case,episode_id=eid,scene=r["scene_id"],capture=str(capture),
                        terminal=r["steps"],baseline_success=r["success"],baseline_spl=r["spl"])
            save(dest/"plan.json",dict(seed=100,arm="handoff",handoff_frame=frame,movement_budget=300,
                                       habitat_config=str(ONLINE/"vln_r2r.yaml"),task=task))
            (dest/"prompt.txt").write_text(PROMPT.format(instruction=r["episode_instruction"],frame=frame,budget=300))
            cases.append(dict(case=case,episode_id=eid,baseline=original,alarm=alarm,full_control=None))
    assert len(cases)==44 and len(unchanged)==56 and len({r["episode_id"] for r in cases+unchanged})==100
    save(OUT/"cohort.json",dict(cases=cases,unchanged=unchanged,rounds=10))
    initial_bank()
    return cases,unchanged


def lane_run(lane,gpu):
    import run_rxr_recovery_harness as harness
    cases = read(OUT/"cohort.json")["cases"][lane::2]
    policy = load_policy(0,100)
    for number in range(1,11):
        bank = version(number-1)
        while not (bank/"revision.json").is_file():
            time.sleep(3)
        assert read(bank/"revision.json")["sha256"] == bank_hash(bank/"files")
        for row in cases:
            case = row["case"]
            directory = OUT/f"round_{number}"/case
            directory.mkdir(parents=True, exist_ok=True)
            if (directory/"score.json").exists():
                verify(row,read(directory/"score.json"))
                continue
            prior = sorted(directory.glob("attempt_*"))
            for attempt in prior:
                if (attempt/"result.json").exists():
                    finalize(directory,attempt,row)
                    break
            else:
                attempt = directory/f"attempt_{len(prior)+1:03d}"
                work = attempt/"workspace"
                shutil.copytree(bank/"files",work)
                save(OUT/f"lane{lane}.json",dict(phase="running",round=number,case=case,gpu=gpu,pid=os.getpid(),at=now()))
                args = SimpleNamespace(case=OUT/"inputs"/case,output=attempt,gpu=gpu,model=MODEL,effort=EFFORT,
                    handoff_supervision=OUT/f"supervisor{lane}/config.json",keep_streamvln=True,resume_first_handoff=None,
                    responses_endpoint=None,resident_policy=policy,codex_launcher=str(BINARY),
                    handoff_controller=functools.partial(control,work=work))
                try:
                    harness.run(args,None)
                    finalize(directory,attempt,row)
                except Exception as exc:
                    save(attempt/"error.json",dict(reason=repr(exc),at=now()))
                    raise
        save(OUT/f"lane{lane}.json",dict(phase="round_complete",round=number,gpu=gpu,pid=os.getpid(),at=now()))
    while True:
        time.sleep(60)


def main():
    cases,unchanged = prepare()
    for lane in range(2):
        cfg = read(OUT/f"supervisor{lane}/config.json")
        with build_opener(ProxyHandler({})).open(cfg["endpoint"].replace("/chat/completions","/models"),timeout=4) as resp:
            assert cfg["model"] in [r["id"] for r in json.load(resp)["data"]]
    workers, locks = {}, []
    def start(lane,gpu,uuid):
        env = model_environment("streamvln",gpu)
        env.update(CUDA_VISIBLE_DEVICES=uuid,CUDA_DEVICE_ORDER="PCI_BUS_ID",PYTHONUNBUFFERED="1")
        with (OUT/f"lane{lane}.log").open("ab") as log:
            return subprocess.Popen([sys.executable,"-Bu",__file__,str(lane),str(gpu)],cwd=ONLINE,
                                    env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
    devices = []
    raw = subprocess.check_output(["nvidia-smi","--query-gpu=index,uuid,memory.free","--format=csv,noheader,nounits"],text=True)
    for gpu,uuid,free in sorted((s.split(", ") for s in raw.splitlines()), key=lambda s:int(s[2]), reverse=True):
        if int(free)<22000: continue
        lock = open(f"/tmp/vln_2026_gpu_{gpu}.lock","a")
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            lock.close()
            continue
        locks.append(lock)
        devices.append((int(gpu),uuid))
        if len(devices)==2:break
    assert len(devices)==2
    for lane,(gpu,uuid) in enumerate(devices):
        workers[lane]=start(lane,gpu,uuid)
    failures=[0,0]
    for number in range(1,11):
        rd=OUT/f"round_{number}"
        while True:
            rows=[read(path) for path in rd.glob("*/score.json")]
            state=dict(round=number,rounds=10,bank=f"W{number-1}",phase="running",updated=now(),
                       current=metrics(rows),original=metrics(r["original"] for r in rows),devices=devices)
            save(OUT/"status.json",state)
            if len(rows)==44:break
            for lane,proc in list(workers.items()):
                if proc.poll() is not None:
                    failures[lane]+=1
                    if failures[lane]>3: raise RuntimeError(f"Lane {lane} exited repeatedly; inspect lane log")
                    workers[lane]=start(lane,*devices[lane])
            time.sleep(5)
        state.update(phase="round_complete",full100=metrics(rows+unchanged))
        save(rd/"summary.json",state)
        if number<10:
            save(OUT/"status.json",dict(state,phase="updating_memory"))
            for retry in range(3):
                try:
                    evolve(number,rd,cases,model="gpt-6.2-astra",effort="xhigh")
                    break
                except Exception:
                    if retry==2:raise
                    time.sleep(5)
    save(OUT/"status.json",dict(state,phase="completed_models_resident"))
    for proc in workers.values():proc.wait()


if __name__=="__main__":
    if len(sys.argv)==3:
        lane_run(int(sys.argv[1]),int(sys.argv[2]))
    else:
        OUT.mkdir(parents=True,exist_ok=True)
        with (OUT/"queue.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            try:main()
            except Exception as exc:
                save(OUT/"error.json",dict(at=now(),reason=repr(exc)))
                raise
