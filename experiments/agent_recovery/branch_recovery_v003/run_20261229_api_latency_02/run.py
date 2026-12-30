"""Time a direct Codebot credential with the same text and images as the earlier probe."""
import getpass
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PREV = HERE.parent / "run_20261229_api_latency_01"
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
sys.path.insert(0, str(PREV))
import probe
import text_probe

class DirectSession(probe.requests.Session):
    def post(self, *args, **kwargs):
        kwargs["timeout"] = (600, 1200)
        return super().post(*args, **kwargs)

def main():
    os.umask(0o077)
    cases = [probe.payload("stream", episode) for episode in ("11", "70")]
    if not sys.stdin.isatty():
        raise RuntimeError("A hidden terminal input is required")
    key = getpass.getpass("READY ")
    if not key.startswith("sk-"):
        raise ValueError("Invalid key format")
    with (OUT / "measurements.jsonl").open("x") as f:
        def record(row):
            line = json.dumps(row)
            print(line, file=f, flush=True)
            print(line, flush=True)
            return row.get("http") not in (401, 402, 403, 404, 429)
        good = False
        for i in range(1, 6):
            row = text_probe.probe((key, "candidate", i))
            if not record(row):
                return
            good |= row.get("expected_text", False)
        if good:
            with patch.object(probe.requests, "Session", DirectSession):
                for meta, body in cases:
                    if not record(probe.measure(meta, body, key)):
                        break

if __name__ == "__main__":
    main()
