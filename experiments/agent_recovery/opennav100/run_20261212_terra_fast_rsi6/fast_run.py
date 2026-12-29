"""Run six full OpenNav100 rounds and overlap memory writing with native navigation."""
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
import fcntl
import functools
import shutil
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / "run_20261211_from_start_rsi8"))
import full_start as full
from full_start import queue, rounds, read, save, now

OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
full.OUT = queue.OUT = rounds.OUT = OUT
full.ROUNDS = 6
queue.MODEL = "gpt-6.1-terra"
queue.EFFORT = "high"
TIER = "priority"
WRITER = "gpt-6.3-astra"
queue.control = functools.partial(queue.control, model=queue.MODEL, effort=queue.EFFORT, service_tier=TIER)


def execute(task, row, cfg_lane):
    if task["role"] == "recovery" and task["index"] == 1:
        attempt = Path(task["attempt"])
        number = int(attempt.parents[1].name.split("_")[1])
        bank = rounds.version(number - 1)
        meta = read(bank / "revision.json")
        work = attempt / "workspace"
        if not work.exists():
            shutil.copytree(bank / "files", work)
        if rounds.bank_hash(work) != meta["sha256"]:
            raise RuntimeError("Unexpected memory at first intervention")
        save(attempt / "bank.json", dict(bank=bank.name, sha256=meta["sha256"], at=now()))
    return full.execute(task, row, cfg_lane)


def summarize(number, rows):
    status = OUT / f"round_{number}" / "memory_status.json"
    config = OUT / "astra_launcher.json"
    while True:
        launcher = read(config)["launcher"] if config.is_file() else str(HERE / "codex-astra")
        info = dict(bank=f"W{number}", model=WRITER, effort="xhigh", service_tier=TIER, launcher=launcher)
        for retry in range(3):
            save(status, dict(info, phase="writing", attempt=retry + 1, at=now()))
            try:
                rounds.evolve(number, status.parent, rows, model=WRITER, effort="xhigh",
                              from_start=True, service_tier=TIER, launcher=launcher)
                save(status, dict(info, phase="published", at=now()))
                return
            except Exception:
                reason = traceback.format_exc()
                print(reason, flush=True)
                if retry < 2:
                    time.sleep(5)
        # Never let queued interventions use stale memory after a writer failure.
        save(status, dict(info, phase="blocked", reason=reason, at=now()))
        stamp = config.stat().st_mtime_ns if config.exists() else None
        while (config.stat().st_mtime_ns if config.exists() else None) == stamp:
            time.sleep(5)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        lock = stack.enter_context((OUT / "queue.lock").open("a"))
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        rows = full.prepare()
        slots = queue.gpu_pools(stack)
        writer = stack.enter_context(ThreadPoolExecutor(max_workers=1))
        for number in range(1, full.ROUNDS + 1):
            summary = OUT / f"round_{number}" / "summary.json"
            if summary.exists():
                state = read(summary)
                continue
            if (rounds.version(number - 1) / "revision.json").is_file():
                ready = Future()
                ready.set_result(None)
            else:
                ready = writer.submit(summarize, number - 1, rows)
            state = queue.run_round(number, rows, [], slots, total_rounds=full.ROUNDS,
                                    execute=execute, memory_future=ready)
        save(OUT / "status.json", dict(state, phase="completed_models_resident"))
        while True:
            time.sleep(60)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        save(OUT / "queue_error.json", dict(reason=traceback.format_exc(), at=now()))
        raise
