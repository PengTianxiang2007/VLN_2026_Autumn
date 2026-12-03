"""Calculate observed waiting overhead on scored successes with no Qwen alarm."""
import fcntl
import json
import math
from pathlib import Path


def summarize(batch_dirs):
    completed = set()
    successes = 0
    ids = []
    total = moving_wait = terminal_wait = 0.0
    for batch in batch_dirs:
        dest = batch / "online"
        result_file = dest / "result.json"
        if not result_file.exists():
            continue
        for line in result_file.read_bytes().splitlines(keepends=True):
            if not line.endswith(b"\n"):
                continue
            row = json.loads(line)
            eid = str(row["episode_id"])
            if eid in completed:
                raise ValueError(f"Duplicate episode {eid}")
            completed.add(eid)
            if row["success"] != 1 or not all(math.isfinite(row[k]) for k in ("spl","os","ne","ndtw")):
                continue
            successes += 1
            review = json.loads((dest / row["capture"] / "qwen_supervision/result.json").read_bytes())
            if review["first_alarm"] is not None:
                continue
            if review["last_confirmed_node"] != review["terminal"] or review["terminal"] != row["steps"]:
                raise ValueError(f"Incomplete supervision for {eid}")
            ids.append(eid)
            total += row["navigation_wall_s"]
            moving_wait += review["action_wait_s"]
            terminal_wait += review["terminal_wait_s"]
    n = len(ids)
    wait = moving_wait + terminal_wait
    return dict(all_completed=len(completed), scored_successes=successes, count=n, episode_ids=ids,
                mean_total_s=total/n if n else None, mean_action_wait_s=moving_wait/n if n else None,
                mean_terminal_wait_s=terminal_wait/n if n else None, mean_wait_s=wait/n if n else None,
                wait_increase_pct=100*wait/(total-wait) if n else None)


if __name__ == "__main__":
    from . import run as queue
    # Wait for the existing coordinator to close its files. No GPU access or periodic checks.
    with (queue.OUT / "queue.lock").open() as lock:
        fcntl.flock(lock, fcntl.LOCK_SH)
        path = queue.OUT / "wait_summary.json"
        result = queue.read(path)
        if "successful_no_alarm" not in result:
            group = summarize([queue.first.OUT, queue.OUT])
            if group["all_completed"] != result["completed"]:
                raise ValueError("Group was calculated on a different cohort")
            queue.save(path, dict(result, successful_no_alarm=group))
