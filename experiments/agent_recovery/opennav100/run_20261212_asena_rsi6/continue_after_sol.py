"""Resume the original ASENA/Terra series for rounds 7–10 after Sol finishes or is explicitly paused."""
import argparse
import fcntl
import os
import signal
import subprocess
import time
import traceback

from asena_run import BASELINE, OUT, rsi
from third_supervisor import NAV_GPUS, QWEN_GPUS

SOL = OUT.parent / "run_20261212_asena_sol_xhigh_rsi6"
TARGET = 10


def record(phase):
    state = dict(phase=phase, at=rsi.now(), pid=os.getpid(), predecessor=str(SOL),
                 first_round=7, total_rounds=TARGET)
    rsi.save(OUT / "transition-r7-r10.json", state)
    print(state["at"], phase, flush=True)


def sol_finished():
    status = rsi.read(SOL / "status.json")
    if (status["phase"], status["round"], status["rounds"]) != ("completed", 6, 6):
        return False
    summary = rsi.read(SOL / "round_6/summary.json")
    return (summary["round"] == 6 and summary["phase"] == "round_complete"
            and summary["current"]["scored"] == status["current"]["scored"] == 100)


def wait_for_sol(*, allow_paused=False):
    record("waiting_for_sol")
    while True:
        # Sol holds this lock through shutdown of all its workers and GPU 3 server.
        with (SOL / "transition.lock").open("r") as lock:
            fcntl.flock(lock, fcntl.LOCK_SH)
            if allow_paused:
                status = rsi.read(SOL / "status.json")
                transition = rsi.read(SOL / "transition.json")
                if status["phase"] != "paused" or transition["phase"] != "paused":
                    raise RuntimeError("Sol must be paused before the manual switch")
                break
            if sol_finished():
                break
        # Leave the lock available if Sol needs to resume after an interruption.
        time.sleep(15)
    record("waiting_for_gpu_release")
    while True:
        text = subprocess.check_output(["nvidia-smi", "--query-gpu=index,memory.free",
                                        "--format=csv,noheader,nounits"], text=True)
        free = {int(k): int(v) for k, v in (line.split(",") for line in text.splitlines())}
        if free[QWEN_GPUS[2]] >= 35000 and all(free[g] >= 22000 for g in NAV_GPUS):
            return
        time.sleep(10)


def check_terra():
    if not rsi.read(BASELINE / "validation.json")["passed"]:
        raise ValueError("ASENA baseline validation failed")
    config = rsi.queue.control.keywords
    if (config["model"], config["effort"], config["service_tier"], rsi.terra.WRITER, rsi.terra.TIER) != (
            "gpt-6.1-terra", "high", "priority", "gpt-6.3-astra", "priority"):
        raise ValueError("Expected the original fast Terra/Astra settings")
    for i in range(1, 7):
        summary = rsi.read(OUT / f"round_{i}/summary.json")
        if summary["round"] != i or summary["current"]["scored"] != 100 or summary["phase"] != "round_complete":
            raise ValueError(f"Incomplete Terra round {i}")
    rsi.check_bank(5)


def main(*, allow_paused=False):
    with (OUT / "extension.lock").open("a") as exclusive:
        fcntl.flock(exclusive, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            check_terra()
            wait_for_sol(allow_paused=allow_paused)
            record("resuming_terra")
            # The driver skips existing summaries and creates W6 from Terra round 6.
            rsi.main(three_lanes=True, total_rounds=TARGET)
            record("completed")
        except Exception:
            rsi.save(OUT / "queue-r7-r10-error.json", dict(at=rsi.now(), reason=traceback.format_exc()))
            record("failed")
            raise


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    parser = argparse.ArgumentParser()
    parser.add_argument("--sol-paused", action="store_true",
                        help="Start after an explicit Sol pause and release of its GPU workers")
    main(allow_paused=parser.parse_args().sol_paused)
