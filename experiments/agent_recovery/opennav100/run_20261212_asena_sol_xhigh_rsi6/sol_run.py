"""Run ASENA/Sol with priority recovery and standard Astra memory updates."""
import fcntl
from functools import partial
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "run_20261212_asena_rsi6"))
import asena_run as asena
from asena_run import rsi

PREVIOUS = asena.OUT
OUT = PREVIOUS.parent / HERE.name
ROUNDS = 6
TERRA_ROUNDS = 10
MAX_RECOVERY = 20
RECOVERY_TIMEOUT_S = 1800
RECOVERY_TIER = "priority"
IMPROVER_TIER = "default"

# Spawned workers must bind both the simulator manifest and the actual Codex tool
# session. The original queue.control partial captured Terra and its tier at import.
rsi.OUT = rsi.terra.OUT = rsi.full.OUT = rsi.queue.OUT = rsi.rounds.OUT = OUT
rsi.queue.MODEL = "gpt-6.2-sol"
rsi.queue.EFFORT = "high"
# success_run reads terra.TIER for both the writer session and its revision metadata.
rsi.terra.TIER = IMPROVER_TIER
rsi.queue.control = partial(rsi.control, navigator="ASENA-VLN-4B", model=rsi.queue.MODEL,
                            effort=rsi.queue.EFFORT, service_tier=RECOVERY_TIER,
                            first_tool_timeout_s=RECOVERY_TIMEOUT_S, next_tool_timeout_s=RECOVERY_TIMEOUT_S)


def transition(phase, **fields):
    state = dict(at=rsi.now(), pid=os.getpid(), phase=phase, predecessor=str(PREVIOUS),
                 required_round=TERRA_ROUNDS, rounds=ROUNDS,
                 recovery_tier=RECOVERY_TIER, improver_tier=IMPROVER_TIER, **fields)
    rsi.save(OUT / "transition.json", state)
    print(state["at"], phase, flush=True)


def terra_finished():
    state = rsi.read(PREVIOUS / "status.json")
    if state.get("phase") != "completed" or state.get("round") != TERRA_ROUNDS:
        return False
    summary = rsi.read(PREVIOUS / f"round_{TERRA_ROUNDS}" / "summary.json")
    return (state["rounds"] == TERRA_ROUNDS and summary["round"] == TERRA_ROUNDS
            and summary["phase"] == "round_complete" and summary["current"]["scored"] == 100)


def wait_for_terra():
    transition("waiting_for_terra")
    while True:
        # The predecessor holds the exclusive lock through cleanup of its GPU workers.
        with (PREVIOUS / "queue.lock").open("r") as lock:
            fcntl.flock(lock, fcntl.LOCK_SH)
            if terra_finished():
                break
        # If Terra was interrupted, leave everything free for it to resume.
        time.sleep(15)
    transition("waiting_for_gpu_release")
    from third_supervisor import NAV_GPUS, QWEN_GPUS
    while True:
        text = subprocess.check_output(["nvidia-smi", "--query-gpu=index,memory.free",
                                        "--format=csv,noheader,nounits"], text=True)
        free = {int(k): int(v) for k, v in (line.split(",") for line in text.splitlines())}
        if free[QWEN_GPUS[2]] >= 35000 and all(free[g] >= 22000 for g in NAV_GPUS):
            return
        time.sleep(10)


def main():
    if not rsi.read(asena.BASELINE / "validation.json")["passed"]:
        raise ValueError("Invalid ASENA paired baseline")
    OUT.mkdir(parents=True, exist_ok=True)
    if not (OUT / "policy.json").exists():
        rsi.prepare_run()
    with (OUT / "transition.lock").open("a") as exclusive:
        fcntl.flock(exclusive, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            wait_for_terra()
            rsi.check_bank(0)
            transition("launching_sol")
            rsi.main(three_lanes=True, total_rounds=ROUNDS, max_recovery=MAX_RECOVERY)
            transition("completed")
        except Exception:
            rsi.save(OUT / "queue_error.json", dict(at=rsi.now(), reason=traceback.format_exc()))
            transition("failed")
            raise


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    main()
