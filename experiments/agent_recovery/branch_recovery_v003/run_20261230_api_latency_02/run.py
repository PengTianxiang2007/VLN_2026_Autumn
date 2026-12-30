"""Send the same 15 different review requests once serially and once together."""
from datetime import datetime, timezone
import getpass, json, multiprocessing as mp, os, sys, time
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
FULL = ROOT / "outputs/agent_recovery/codex_branch_v002/run_20261229_v3_prompt_01/b_full"
sys.path.insert(0, str(HERE.parent / "run_20261229_api_latency_01"))
import probe

IDS = "7 11 13 40 42 52 70 94 116 140 150 156 166 171 176".split()
BEFORE = IDS[1::2]
AFTER = IDS[::2]
CTX = mp.get_context("fork")


def prepare(eid):
    if eid in ("11", "70"):
        return probe.payload("stream", eid)
    folder = FULL / "episodes" / eid
    a = folder / probe.read(folder / "scored.json")["attempt"]
    sn = probe.read(a / "alarm-001" / "snapshot.json")
    def image(i):
        return a / "rgb" / f"{i:04d}.png"
    review = (probe.DelayedReview if "alarm_frame" in sn else probe.LiveReview)(sn, image)
    assert len(review.frames) == 18
    body = probe.v1.request_body(review.state, review.frames, image, "gpt-6.2-sol", "high")
    return dict(expert="stream", episode=eid, frame=sn["frame"], images=18), body


def measure(eid, phase):
    info, body = prepared[eid]
    meta = dict(info, phase=phase, concurrency=15 if phase == "batch" else 1)
    class DirectSession(probe.requests.Session):
        def post(self, *args, **kwargs):
            self.trust_env = False
            kwargs.update(proxies={}, timeout=(600, 1200))
            result = super().post(*args, **kwargs)
            meta["direct"] = (result.raw._connection.sock.getpeername()[1] == 443
                              if result.raw._connection.sock else None)
            meta["retry_after"] = result.headers.get("Retry-After")
            return result
    if phase == "batch":
        barrier.wait(timeout=60)
    meta["start"] = time.perf_counter() - origin
    with patch.object(probe.requests, "Session", DirectSession):
        row = probe.measure(meta, body, key)
    row["finish"] = time.perf_counter() - origin
    return row


def concurrent(eid):
    return measure(eid, "batch")


def main():
    global prepared, key, barrier, origin
    os.umask(0o077)
    prepared = {eid: prepare(eid) for eid in IDS}
    assert len(prepared) == 15
    if not sys.stdin.isatty():
        raise RuntimeError("Hidden input required")
    key = getpass.getpass("READY ")
    if not key.startswith("sk-") or len(key) != 67:
        raise ValueError("Credential format")
    OUT.mkdir(exist_ok=True, parents=True)
    barrier = CTX.Barrier(15)
    origin = time.perf_counter()
    with (OUT / "measurements.jsonl").open("x") as stream:
        def record(row):
            print(json.dumps(row), file=stream, flush=True)
            print(row["phase"], row["episode"], row.get("http"), row["elapsed_s"],
                  row.get("error", ""), row.get("verdict", ""), flush=True)
            return row.get("http") not in (401, 402, 403, 404, 429)
        for eid in BEFORE:
            if not record(measure(eid, "before")):
                return
        print("batch start", datetime.now(timezone.utc).isoformat(), flush=True)
        with CTX.Pool(15) as pool:
            ok = [record(row) for row in pool.imap_unordered(concurrent, IDS, chunksize=1)]
        if not all(ok):
            return
        for eid in AFTER:
            if not record(measure(eid, "after")):
                return

if __name__ == "__main__":
    main()
