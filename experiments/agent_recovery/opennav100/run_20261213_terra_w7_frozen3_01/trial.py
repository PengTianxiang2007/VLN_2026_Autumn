"""One independent frozen-W7 evaluation with concurrent recovery and native workers."""
from concurrent.futures import Future
from contextlib import ExitStack
import fcntl
import os
from pathlib import Path
import signal
import sys
from types import SimpleNamespace
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
sys.path.insert(0, str(ROOT / "scripts"))
import run_opennav_rsi as entry
from run_opennav_rsi import rsi

BANK = OUT.parent / "run_20261212_asena_rsi6/banks/W7"
DIGEST = "78082d4eab3294c05f048fb8c102622c8de543dbc04cc87769a15fa8e9b7b170"


def setup(index, endpoint):
    args = SimpleNamespace(harness="responses", responses_endpoint="https://cf.api.fan/v1/responses",
                           bank=BANK, rounds=1, qwen_endpoints=[endpoint, endpoint], run_id="frozen")
    entry.configure(args)
    out = OUT / f"trial_{index}"
    rsi.OUT = rsi.terra.OUT = rsi.full.OUT = rsi.queue.OUT = rsi.rounds.OUT = out
    rsi.full.ROUNDS = 8
    if (rsi.queue.MODEL, rsi.queue.EFFORT, rsi.terra.TIER) != ("gpt-6.1-terra", "high", "default"):
        raise ValueError("Unexpected recovery configuration")
    return args


def run(index, endpoint, navigation, simulator, limit):
    args = setup(index, endpoint)
    out = rsi.OUT
    out.mkdir(exist_ok=True, parents=True)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    key = sys.stdin.readline().strip()
    if not key:
        raise RuntimeError("Missing recovery credential")
    with ExitStack() as stack:
        lock = stack.enter_context((out / "queue.lock").open("a"))
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        rows = entry.prepare(args, 7, DIGEST)
        if len(rows) != 100 or rsi.check_bank(7) != DIGEST:
            raise ValueError("Incompatible input")
        if (out / "round_8/summary.json").is_file():
            return
        os.environ["RECOVERY_API_KEY"] = key
        slots = rsi.queue.gpu_pools(stack, navigation_devices=(navigation,),
                                    recovery_devices=(4, 6) if simulator == -1 else (simulator,), max_recovery=limit)
        rsi.save(out / "allocation.json", [{k:v for k,v in slot.items() if k != "pool"} for slot in slots])
        ready = Future()
        ready.set_result(None)  # Copy W7 only at the first actual intervention.
        print(rsi.now(), "Starting", index, len(rows), "tasks", len(slots)-1, "recovery slots", flush=True)
        state = rsi.queue.run_round(8, rows, [], slots, total_rounds=8, execute=rsi.terra.execute,
                                    memory_future=ready)
        if state["current"]["scored"] != 100 or rsi.check_bank(7) != DIGEST:
            raise RuntimeError("Incomplete evaluation or memory drift")
        rsi.save(out / "status.json", dict(state, phase="completed", policy=rsi.POLICY))
        print(rsi.now(), "Complete", index, flush=True)


if __name__ == "__mp_main__":
    setup(int(sys.argv[1]), sys.argv[2])
elif __name__ == "__main__":
    try:
        run(int(sys.argv[1]), sys.argv[2], *map(int, sys.argv[3:]))
    except BaseException:
        rsi.save(OUT / f"trial_{sys.argv[1]}_error.json", dict(at=rsi.now(), error=traceback.format_exc()))
        raise
