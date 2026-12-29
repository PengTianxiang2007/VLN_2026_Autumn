"""Detached health check and bounded recovery for this run only."""
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from prepare import HERE, OUT, read, save

RETRYABLE = ("connection reset", "connection refused", "timed out", "timeout", "http 429",
             "cuda out of memory", "cuda error: out of memory", "broken pipe", "worker died")
FATAL = ("assertionerror", "importerror", "modulenotfounderror", "not implemented", "validationerror")


def tail(path):
    if not path.is_file():
        return ""
    with path.open("rb") as f:
        f.seek(max(f.seek(0, 2) - 16384, 0))
        return f.read().decode(errors="replace")


def queue_live():
    with (OUT / "queue.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        return False


def run():
    with (OUT / "watch.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        retries = 0
        idle = 0
        last = None
        while not (OUT / "stop_watch").exists():
            state = read(OUT / "status.json")
            live = queue_live()
            idle = 0 if live else idle + 1
            complete = state.get("phase") == "completed"
            scores = [len(list((OUT / f"round_{n}").glob("R*/score.json"))) for n in range(1, 5)]
            service = max(OUT.glob("service-*/service.json"), key=lambda f:f.stat().st_mtime).parent
            error = ""
            if not live and not complete:
                pieces = [tail(service / "qwen.log")]
                pieces += [tail(p) for p in sorted(service.glob("navigation_*.log"))]
                for q in sorted(OUT.glob("round_*/*/attempt_*/error.json"), key=lambda f:f.stat().st_mtime)[-2:]:
                    if q.stat().st_mtime >= (service / "service.json").stat().st_mtime:
                        pieces.append(tail(q))
                errors = [line.strip() for line in "\n".join(pieces).splitlines()
                          if any(k in line.lower() for k in (*RETRYABLE,*FATAL,"error:","exception:"))]
                error = "\n".join(errors[-12:]) or state.get("error") or "Queue process exited"
            info = dict(checked=datetime.now(timezone.utc).isoformat(), watch_pid=os.getpid(), queue_live=live,
                        phase=state.get("phase"), scored_per_round=scores, service=service.name,
                        recovery_attempts=retries, error=error)
            save(OUT / "watch.json", info)
            signature = (live, info["phase"], scores, service.name, error)
            if signature != last:
                with (OUT / "watch_events.jsonl").open("a") as f:
                    f.write(json.dumps(info, ensure_ascii=False) + "\n")
                last = signature
            if complete and scores == [20, 20, 20, 20]:
                return
            transient = any(k in error.lower() for k in RETRYABLE) and not any(k in error.lower() for k in FATAL)
            if idle >= 3 and retries < 3 and transient:
                subprocess.run([sys.executable, str(HERE / "run.py"), "start"], check=True)
                retries += 1
                idle = 0
            time.sleep(20)


if __name__ == "__main__":
    if sys.argv[1:] == ["start"]:
        with (OUT / "watch.log").open("ab") as log:
            p = subprocess.Popen([sys.executable, "-Bu", __file__], cwd=HERE, stdin=subprocess.DEVNULL,
                                 stdout=log, stderr=log, start_new_session=True)
        print(p.pid)
    else:
        run()
