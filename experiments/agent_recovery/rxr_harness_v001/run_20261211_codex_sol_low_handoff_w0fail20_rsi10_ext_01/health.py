"""Persist progress, preserve paused runs and recover transient service/queue outages."""
from datetime import datetime, timezone
import fcntl
import json
import os
import signal
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

from prepare import BASE, COHORT, HERE, OUT, ROOT, ROUNDS, read, save

LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))
ENDPOINTS = ["http://127.0.0.1:38269/v1/chat/completions","http://127.0.0.1:48473/v1/chat/completions"]
TRANSIENT = ("out of memory","timed out","timeout","connection reset","reset by peer","connection refused",
             "connection closed","broken pipe","429","502","503","504","temporary","network","disconnected")


def now():
    return datetime.now(timezone.utc).isoformat()


def live():
    with (OUT/"queue.lock").open("a") as f:
        try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return True
        return False


def service_ok(url):
    try:
        with LOCAL.open(url.replace("chat/completions","models"),timeout=4) as response:
            return any(m["id"]=="route53-qwen27b" for m in json.load(response)["data"])
    except (OSError,ValueError):return False


def emit(kind,**fields):
    with (OUT/"health_events.jsonl").open("a") as f:
        f.write(json.dumps(dict(at=now(),kind=kind,**fields))+"\n")


def main():
    with (OUT/"health.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        restarts=0;last_restart=0;last=None
        while True:
            s=read(OUT/"status.json") if (OUT/"status.json").exists() else {}
            phase=s.get("phase")
            if (OUT/"stop_watch").exists() or phase=="paused_by_user":return
            running=live();timestamp=time.time()
            counts=[len(list((OUT/f"round_{i}").glob("R*/score.json"))) for i in range(1,ROUNDS+1)]
            screening=len(list((OUT/"screen").glob("R*/score.json")))
            active=s.get("active") or {}
            idle={}
            for a in active.values():
                if "attempt" not in a:continue
                p=OUT/a["stage"]/a["case"]/a["attempt"]
                logs=[f for pattern in ("actions.jsonl","placement.json","intervention_*/context.jsonl","streamvln_*/qwen_supervision/events.jsonl") for f in p.glob(pattern)]
                if logs:idle[a["case"]]=round(timestamp-max(f.stat().st_mtime for f in logs))
            if running:
                for a in active.values():
                    case = a.get("case")
                    # Codex has its own 600 s message deadline and Qwen has a
                    # 120 s RPC timeout. Allow both plus initialization margin.
                    if idle.get(case,0) <= 1200:
                        continue
                    pid = a.get("pid")
                    try:
                        cmd = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
                        if os.fsencode(HERE/"worker.py") in cmd and os.fsencode(case) in cmd:
                            os.kill(pid, signal.SIGTERM)
                            emit("recycle_stalled_worker",pid=pid,case=case,idle_s=idle[case])
                    except (FileNotFoundError,ProcessLookupError):
                        pass
            models=[service_ok(url) for url in ENDPOINTS]
            if running and any(models):
                for i,healthy in enumerate(models):
                    endpoint=ENDPOINTS[i if healthy else 1-i]
                    p=OUT/f"supervision_{i}"/"config.json";cfg=read(p)
                    if cfg["endpoint"]!=endpoint:
                        cfg["endpoint"]=endpoint;save(p,cfg)
                        emit("qwen_rerouted",lane=i,endpoint=endpoint)
            errors=sorted(OUT.glob("*/*/attempt_*/error.json"),key=lambda p:p.stat().st_mtime)
            recent=read(errors[-1])["message"][:600] if errors else ""
            info=dict(checked=now(),pid=os.getpid(),queue_live=running,phase=phase,round=s.get("round"),
                      confirmed=s.get("confirmed"),screened_new=screening,scored_per_round=counts,active=active,
                      last_activity_seconds=idle,technical_errors=len(errors),last_error=recent,
                      supervisor_error=s.get("error"),qwen_ready=models,restarts=restarts)
            save(OUT/"health.json",info)
            signature=(running,phase,counts,screening,len(errors),models,[k for k,v in idle.items() if v>720])
            if signature!=last:
                emit("progress",**info);last=signature
            if phase=="completed" and counts==[COHORT]*ROUNDS:return
            if not running and phase!="completed" and any(models):
                reason=str(s.get("error","")).lower()+" "+recent.lower()
                if (phase not in ("interrupted","paused_by_user") or any(k in reason for k in TRANSIENT)) and restarts<6 and timestamp-last_restart>180:
                    with (OUT/"queue.log").open("ab") as log:
                        proc=subprocess.Popen([str(BASE/"envs/streamvln/bin/python"),"-Bu",str(HERE/"run.py")],
                             cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
                    last_restart=timestamp;restarts+=1;emit("restart",pid=proc.pid,reason=reason[:600])
            time.sleep(20)


if __name__=="__main__":main()
