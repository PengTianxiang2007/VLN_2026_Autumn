"""Causal replay with bounded synchronous reviews and no handoff or scoring inputs."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import fcntl
import json
import os
import sys
import tempfile
import threading
import time
import traceback

from prepare import CFG, HERE, ROOT, OUT, sha
sys.path.insert(0,str(ROOT))
from PIL import Image
from core.evo_recovery import ACTIONS
from core.evo_recovery.memory import Memory, Trace
from core.evo_recovery.grounded import GroundedClient, GroundedMonitor

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def save(path, obj):
    tmp = path.with_suffix(f".{os.getpid()}-{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False))
    tmp.replace(path)


class Archive(Trace):
    def __init__(self, folder, source):
        super().__init__(folder, 500)
        self.source = source
        self.reviews = []
        self.history = []
        self.rejects = 0

    def image(self, i):
        return self.source / super().image(i).name

    def append(self, action):
        i = len(self.rows)
        with Image.open(self.source/f"{i:04d}.png") as im:
            self.thumbs.append(im.convert("RGB").resize((12,8)).tobytes())
        self.rows.append(dict(frame=i, actor="expert" if i else "start", executed=ACTIONS[action] if i else None,
                              observation_ref=f"rgb/{i:04d}.png",proposal_id=i or None,
                              budget=500-i,pose_source="visual_only",motion_evidence=[i-1,i] if i else []))

    def event(self, kind, **row):
        super().event(kind, **row)
        if kind=="review":
            self.reviews.append(row)
        if kind=="inference" and row["job"]=="monitor":
            assert max(row["frames"]) == self.frame
            self.history.append(row["frames"])
        if kind=="ignored_update":
            self.rejects += 1


class Reader:
    def __init__(self, url):
        self.client = GroundedClient(url, CFG["model"])

    def __call__(self, job, payload, ids, trace):
        assert job in ("split","monitor","verify")
        assert all(0<=i<=trace.frame for i in ids)
        for attempt in range(3):
            try:
                row = self.client(job, payload, ids, trace)
                if job == "split":
                    Memory(payload["instruction"], row["parts"])
                elif not row["fact"].strip():
                    raise ValueError("Empty observation")
                return row
            except Exception as err:
                trace.event("invalid_call", job=job, frame=trace.frame, error=str(err)[:240])
                if attempt==2:
                    raise
                if job=="split":
                    payload = dict(payload, format_reminder="Copy every original word verbatim in order. "
                                   "Do not omit conjunctions, add words, or repeat spans.")
                else:
                    payload = dict(payload, format_reminder="Use one short fact, at most 20 words. "
                                   "Use only the displayed frame IDs.",retry=attempt+1)
                time.sleep(1+attempt)


def replay(case, url, folder, card):
    trace = Archive(folder,ROOT/case["capture"])
    client = Reader(url)
    trace.append(None)
    monitor = GroundedMonitor(trace,case["instruction"],client,CFG["sampling"])
    plans = iter(case["proposals"])
    remaining = []
    stopped = False
    try:
        for t, executed in enumerate(case["actions"]):
            assert t == trace.frame
            fresh = not remaining
            if fresh:
                plan = next(plans)
                assert plan["step"] == t
                remaining = list(plan["actions"])
            assert remaining[0] == executed
            proposal = dict(actions=[ACTIONS[x] for x in remaining], generated=fresh,
                            instruction=case["instruction"], proposal_id=t+1,
                            stop_source=plan.get("stop_source","archived") if executed==0 else None)
            for key in ("frames","waypoints","predicted_stop","decoded"):
                if key in plan:
                    proposal[key]=plan[key]
            if fresh:
                trace.event("proposal", frame=t, proposal=proposal)
            monitor.check(proposal)
            remaining.pop(0)
            if executed==0:
                stopped = True
                break
            trace.append(executed)
        if not stopped:
            assert trace.frame==500
            monitor._send(trace.frame,None,"budget")
    finally:
        monitor.close()
    rows = trace.reviews
    assert rows[-1]["reason"]==("stop" if stopped else "budget")
    assert len(rows)==len({r["observed_at"] for r in rows})
    assert all(r["observed_at"]==r["decided_at"]==r["window_end"] for r in rows)
    assert [i for r in rows for i in range(r["first"],r["window_end"]+1)]==list(range(trace.frame+1))
    result = dict(version=CFG["version"],key=case["key"],gpu=card,ended=now(),elapsed=time.perf_counter()-trace.start,
                  reviews=rows,stop=stopped,frames=trace.frame+1,history=trace.history,
                  clauses=len(monitor.memory.clauses),nodes=monitor.memory.nodes,
                  ignored_updates=trace.rejects,calls=trace.calls)
    for label in ("strict","broad"):
        result[label] = next((r["observed_at"] for r in rows if r["alarm_verdict"] in CFG[label]),None)
        result["raw_"+label] = next((r["observed_at"] for r in rows if r["verdict"] in CFG[label]),None)
        if result[label] is not None:
            assert result["raw_"+label] <= result[label]
    if result["strict"] is not None:
        assert result["broad"]<=result["strict"]
    return result


def alive(pid):
    try:
        os.kill(pid,0)
        return True
    except ProcessLookupError:
        return False


def queue(keys, card, finish=None):
    with (OUT/"queue.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        path = OUT/"progress.json"
        state = json.loads(path.read_bytes()) if path.exists() else dict(done={},active={},errors={})
        active, done, errors = state["active"], state["done"], state["errors"]
        for k,v in list(active.items()):
            if not alive(v["pid"]):
                del active[k]
        if finish:
            key, info = finish
            del active[key]
            if "error" in info:
                errors.setdefault(key,[]).append(info)
            else:
                done[key] = info
        pilot = all(k in done for k in keys[:2])
        pool = keys if pilot else keys[:2]
        todo = [k for k in pool if k not in active and k not in done and len(errors.get(k,[]))<2]
        picked = None
        pilot_failed = not pilot and any(len(errors.get(k,[]))>=2 and k not in done for k in keys[:2])
        if pilot_failed:
            (OUT/"pilot_failed").touch()
            (OUT/"all_claimed").touch()
            picked = "exit"
        elif (OUT/"halt").exists():
            picked = "exit"
        elif todo:
            picked = todo[0]
            active[picked] = dict(pid=os.getpid(),gpu=card,started=now())
        elif not active:
            (OUT/"all_claimed").touch()
            picked = "exit"
        elif pilot:
            picked = "exit"
        state.update(pilot_passed=pilot,updated=now(),completed=len(done),total=len(keys))
        save(path, state)
        return picked


def worker(cases, card, url, digest):
    keys = list(cases)
    finish = None
    while True:
        key = queue(keys,card,finish)
        finish = None
        if key=="exit":
            return
        if key is None:
            time.sleep(4)
            continue
        folder = Path(tempfile.mkdtemp(prefix=key+"-",dir=OUT/"attempts"))
        print(now(),card,"start",key,folder.name,flush=True)
        info = dict(attempt=folder.name,gpu=card)
        try:
            obj = replay(cases[key],url,folder,card)
            obj.update(input_sha256=digest,attempt=folder.name)
            save(folder/"result.json",obj)
            info.update({k:obj[k] for k in ("strict","broad","raw_strict","raw_broad","elapsed","stop")})
            print(now(),card,"completed",key,info,flush=True)
        except Exception as err:
            detail = traceback.format_exc()
            (folder/"error.txt").write_text(detail)
            info.update(error=str(err)[:350])
            print(detail,flush=True)
        finish = key,info


def main():
    card,url = int(sys.argv[1]),sys.argv[2]
    assert card in CFG["gpus"] and url.startswith("http://127.0.0.1:")
    payload = (OUT/"cases.json").read_bytes()
    digest=sha(payload)
    assert digest==json.loads((HERE/"inputs.json").read_bytes())["sha256"]
    cases = {r["key"]:r for r in json.loads(payload)}
    assert len(cases)==200
    (OUT/"attempts").mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        jobs=[pool.submit(worker,cases,card,url,digest) for _ in range(3)]
        for job in jobs:
            job.result()


if __name__=="__main__":
    main()
