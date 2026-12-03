"""Complete the 126 scored RxR alarms while the existing 50-case queue keeps running."""
from collections import deque
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
OUT = PROJECT / "outputs" / HERE.relative_to(PROJECT / "experiments")
FIFTY = PROJECT / "outputs/agent_recovery/rxr_harness_v001/run_20261203_codex_deepseek_tool_v2_max_random50_02"
FIVE = PROJECT / "outputs/agent_recovery/rxr_harness_v001/run_20261203_codex_deepseek_tool_v2_max5_01"
WORKER = FIFTY / "source/run.py"
sys.path.insert(0, str(PROJECT))
from core.paths import model_environment, model_python, model_root


def read(p):
    return json.loads(p.read_bytes())


def save(p, value):
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(p)


def now():
    return datetime.now(timezone.utc).isoformat()


def prepare(ref):
    old = {r["case"]:r for r in read(FIFTY / "manifest.json")["cases"]}
    five = read(FIVE / "final_summary.json")["cases"]
    refs = {}
    for f in sorted((ref / "outputs/recovery_ablation/rxr_online500").glob("run_20261202_astra_medium*/full/*/score.json")):
        score = read(f)
        if "spl" in score:
            c = f.parent.name
            if c in refs:
                raise ValueError(f"Ambiguous historical case {c}")
            refs[c] = (score, f.parent / f"attempt_{score['attempt']:02d}")
    assert len(refs) == len({r["episode_id"] for r,_ in refs.values()}) == 126
    assert set(old).isdisjoint(five) and set(old) | set(five) <= set(refs)
    missing = sorted(set(refs) - set(old) - set(five))
    assert len(missing) == 71 and "R032" in missing
    OUT.mkdir(parents=True, exist_ok=False)
    cases = {}
    for c,(score,src) in refs.items():
        eid=score["episode_id"]
        if c in five:
            prev = five[c]["current"]
            assert (prev["episode_id"],prev["original"]) == (eid, score["original"])
        if c in old:
            assert (old[c]["episode_id"],old[c]["original"]) == (eid,score["original"])
        cases[c] = dict(episode_id=eid, baseline=score["original"], reference=str(src),
                        source="five" if c in five else "fifty" if c in old else "new")
    save(HERE / "selection.json", dict(new=missing,cases=cases))
    upstream = read(FIFTY / "manifest.json")
    save(OUT / "manifest.json", dict(cases=cases, new=missing, five=str(FIVE), fifty=str(FIFTY),
         tool_version="Tool v2", model="deepseek-flash", effort="max", seed=100, gpu=1, budget=300,
         worker=str(WORKER), source_sha256=upstream["code_sha256"], created_utc=now(),
         launcher_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
         git=subprocess.check_output(["git","-C",str(PROJECT),"rev-parse","HEAD"],text=True).strip()))
    shutil.copyfile(__file__, OUT / "run.py.snapshot")


def gpu_usage():
    # Habitat EGL clients are graphics processes and are absent from --query-compute-apps.
    table = subprocess.check_output(["nvidia-smi", "-i", "1"], text=True, timeout=15)
    mem = re.search(r"(\d+)MiB\s*/\s*(\d+)MiB", table)
    if not mem:
        raise ValueError("Could not read GPU 1 memory")
    processes = {int(pid):int(mib) for pid,mib in re.findall(
        r"^\|\s*1\s+\S+\s+\S+\s+(\d+)\s+[CG+]+\s+.*?\s+(\d+)MiB\s*\|", table,re.M)}
    return int(mem[2])-int(mem[1]), processes


def metrics(values):
    values = list(values)
    n = len(values)
    k = sum(int(s["success"]) for s in values)
    return dict(scored=n, successes=k, sr=k/n if n else None,
                mean_spl=sum(s["spl"] for s in values)/n if n else None)


def supervise():
    manifest = read(OUT / "manifest.json")
    cases = manifest["cases"]
    pending = deque((c,1) for c in manifest["new"])
    imported, skipped, running, results, plans = set(), {}, {}, {}, {}
    for c,v in read(FIVE / "final_summary.json")["cases"].items():
        results[c] = v["current"]
    for c,row in cases.items():
        plans[c] = read(Path(row["reference"]) / "plan.json")
        assert (plans[c]["seed"],plans[c]["movement_budget"],plans[c]["task"]["episode_id"]) == (100,300,row["episode_id"])
    old_plans = {c:read(FIFTY / "full" / c / "plan.json") for c in cases if cases[c]["source"]=="fifty"}
    env = model_environment("streamvln")
    env.pop("CUDA_VISIBLE_DEVICES",None)
    env["CUDA_DEVICE_ORDER"]="PCI_BUS_ID"
    pair_count = len(os.sched_getaffinity(0)) // 2
    estimates = {}
    started = time.monotonic()
    def stop(sig, frame):
        raise SystemExit(128+sig)
    signal.signal(signal.SIGTERM,stop)
    try:
        while True:
            old = read(FIFTY / "status.json")
            state = old["arms"]["full"]
            for c in old_plans.keys() - results.keys():
                f = FIFTY / "full" / c / "score.json"
                if f.is_file():
                    results[c] = read(f)
            for c in state["technical_skips"].keys() - imported:
                if c not in results:
                    pending.append((c,1))
                imported.add(c)
            for c,(proc,d,slot,attempt) in list(running.items()):
                code=proc.poll()
                if code is None: continue
                del running[c]
                if code==0 and (d/"result.json").is_file():
                    result=read(d/"result.json")
                    assert result["episode_id"]==cases[c]["episode_id"] and result["original"]==cases[c]["baseline"]
                    results[c]=result
                    save(d.parent/"score.json",dict(result,attempt=attempt))
                elif attempt<3:
                    pending.append((c,attempt+1))
                else:
                    skipped[c]=str(d)
            # Keep original CPU pairs available even if its supervisor is about to retry a case.
            reserved={v["cpu_pair"] for c,v in old_plans.items() if c not in results and c not in imported}
            free_slots=sorted(set(range(pair_count)) - reserved - {v[2] for v in running.values()})
            if pending and free_slots:
                free_mib, used = gpu_usage()
                owners={pid:plans[c]["task"]["scene"] for c,pid in state["active"].items()}
                owners.update({v[0].pid:plans[c]["task"]["scene"] for c,v in running.items()})
                for pid in owners.keys() & used.keys():
                    scene=owners[pid]
                    estimates[scene]=max(estimates.get(scene,0),used[pid])
                def cost(scene):
                    return estimates.get(scene, max(estimates.values(),default=1100))+128
                # Free memory includes allocations that recently launched clients still have to make.
                reserved_mib = sum(max(0, estimates.get(scene, used[pid])-used[pid])
                                   if pid in used else cost(scene) for pid,scene in owners.items())
                available=free_mib-1536-reserved_mib
                if used.keys() - owners.keys():
                    free_slots=[]
                for slot in free_slots:
                    if not pending: break
                    c,attempt=pending[0]; need=cost(plans[c]["task"]["scene"])
                    if available<need: break
                    pending.popleft()
                    d=OUT/"full"/c/f"attempt_{attempt:02d}"
                    d.mkdir(parents=True)
                    save(d/"plan.json",dict(plans[c],model="deepseek-flash",effort="max",gpu=1,cpu_pair=slot))
                    for n in ("prompt.txt","checkpoings.json"):
                        shutil.copyfile(Path(cases[c]["reference"])/n,d/n)
                    with (d/"worker.log").open("xb") as log:
                        proc=subprocess.Popen([str(model_python("streamvln")),"-Bu",str(WORKER),"worker",str(d)],
                            env=env,cwd=model_root("streamvln"),stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
                    running[c]=(proc,d,slot,attempt)
                    available-=need
            for c,r in results.items():
                assert (r["episode_id"],r["original"])==(cases[c]["episode_id"],cases[c]["baseline"])
            finished=not running and not pending and old["phase"]=="completed"
            stat=dict(utc=now(),phase=("completed" if len(results)==126 else "incomplete") if finished else "running",
                      supervisor=os.getpid(),target=126,scored=len(results),
                      current=metrics(results.values()),original=metrics(r["original"] for r in results.values()),
                      old_active=state["active"],extra_active={c:v[0].pid for c,v in running.items()},
                      extra_queued=len(pending),old_queued=state["queued"],technical_skips=skipped,
                      wall_s=time.monotonic()-started)
            save(OUT/"status.json",stat)
            if finished:
                save(OUT/"summary.json",dict(stat,results=results))
                for group in ("current","original"):
                    m=stat[group]
                    print(group,m,flush=True)
                with (HERE/"README.md").open("a") as f:
                    f.write(f"\n最终已评分 {len(results)}/126。")
                    for group,label in (("current","DeepSeek"),("original","配对原版")):
                        m=stat[group]
                        f.write(f" {label} SR {m['successes']}/{m['scored']}（{m['sr']:.2%}），平均 SPL {m['mean_spl']:.4f}。")
                    f.write(f" 最终技术跳过 {len(skipped)} 条。\n")
                return
            time.sleep(6)
    finally:
        for proc,_,_,_ in running.values():
            if proc.poll() is None: proc.terminate()
        for proc,_,_,_ in running.values(): proc.wait()


if __name__=="__main__":
    if sys.argv[1]=="launch":
        prepare(Path(sys.argv[2]).resolve())
        with (OUT/"supervisor.log").open("xb") as log:
            proc=subprocess.Popen([sys.executable,"-Bu",__file__,"supervise"],cwd=PROJECT,
                 stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        print("supervisor",proc.pid,str(OUT),flush=True)
    elif sys.argv[1]=="supervise":
        supervise()
