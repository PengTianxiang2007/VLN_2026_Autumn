"""OpenNav100 ASENA-VLN-4B RSI with the existing success-only Terra/Astra pipeline."""
from functools import partial
from pathlib import Path
import signal
import sys
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / "run_20261212_success_only_rsi6"))
import success_run as rsi
from core import rxr_handoff

OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
BASELINE = ROOT / "outputs/reproduction/asenavln_opennav100/run_20261212_01"

# Multiprocessing imports this module before initializing each persistent worker.
rsi.OUT = rsi.terra.OUT = rsi.full.OUT = rsi.queue.OUT = rsi.rounds.OUT = OUT
rsi.queue.BACKBONE = "asenavln"
rsi.full.CONFIG = ROOT / "backbone/streamvln/config/vln_r2r.yaml"
rsi.full.prepare = partial(rsi.full.prepare, paired_results=BASELINE / "result.json")
rsi.queue.control = partial(rsi.queue.control, navigator="ASENA-VLN-4B")
rxr_handoff.PROMPT = rxr_handoff.PROMPT.replace("StreamVLN", "ASENA-VLN-4B")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    if not rsi.read(BASELINE / "validation.json")["passed"]:
        raise ValueError("ASENA baseline did not pass validation")
    try:
        rsi.main(three_lanes=True, total_rounds=6)
    except Exception:
        rsi.save(OUT / "queue_error.json", dict(at=rsi.now(), reason=traceback.format_exc()))
        raise
