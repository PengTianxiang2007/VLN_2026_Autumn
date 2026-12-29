"""Preserve the already-loaded evaluators at their final summary write."""
import ast
import json
import os
from pathlib import Path
import sys
import tempfile
import time

from run import OUT, save


def score_rows(folder):
    return [json.loads(line) for line in (folder/"result.json").read_text().splitlines()]


def native_summary(folder):
    with (folder/"navigation.log").open("rb") as log:
        log.seek(max(0, log.seek(0, 2) - 32768))
        for line in reversed(log.read().decode(errors="replace").splitlines()):
            start = line.find("{'sucs_all':")
            if start >= 0:
                summary = ast.literal_eval(line[start:])
                if summary["length"] == 50:
                    return summary


def retain():
    state = json.loads((OUT/"status.json").read_bytes())
    state["retain_models_after_completion"] = True
    control = Path(tempfile.mkdtemp(prefix="opennav100-resident-"))
    state["retention_directory"] = str(control)
    state["retention_monitor"] = os.getpid()
    # The live evaluators open summary.json only after every score and
    # distributed metric is final. A FIFO with no reader holds that open.
    for lane in range(2):
        fifo = control/f"lane{lane}.fifo"
        os.mkfifo(fifo, 0o600)
        (OUT/f"lane{lane}/summary.json").symlink_to(fifo)
    save(OUT/"status.json", state)
    pending = {0, 1}
    while pending:
        for lane in pending.copy():
            folder = OUT/f"lane{lane}"
            worker = state["workers"][lane]
            if not Path(f"/proc/{worker}").exists():
                raise RuntimeError(f"Lane {lane} exited before resident standby")
            children = Path(f"/proc/{worker}/task/{worker}/children").read_text().split()
            if not any(Path(f"/proc/{pid}/wchan").read_text().strip() == "wait_for_partner" for pid in children if Path(f"/proc/{pid}/wchan").exists()):
                continue
            summary = native_summary(folder)
            expected = {str(e["episode_id"]) for e in json.loads((folder/"manifest.json").read_bytes())["episodes"]}
            rows = score_rows(folder)
            if not summary or len(rows) != 50 or {str(r["episode_id"]) for r in rows} != expected:
                raise RuntimeError(f"Lane {lane} reached standby with incomplete scores")
            # Replace the link atomically. The open syscall keeps its FIFO inode.
            save(folder/"summary.json", summary)
            pending.remove(lane)
            state["resident_lanes"] = sorted({0,1} - pending)
            save(OUT/"status.json", state)
        if pending:
            time.sleep(10)
    rows = [row for lane in range(2) for row in score_rows(OUT/f"lane{lane}")]
    assert len({str(r["episode_id"]) for r in rows}) == 100
    save(OUT/"summary.json", dict(scored=100,successes=sum(r["success"] for r in rows),
                                  mean_spl=sum(r["spl"] for r in rows)/100))
    save(OUT/"status.json", dict(state, phase="completed_models_resident"))


if __name__ == "__main__":
    retain()
