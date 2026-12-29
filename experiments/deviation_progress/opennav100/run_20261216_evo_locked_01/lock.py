"""Require the preregistered development gate and freeze one eligible policy."""
from reserve import HERE, WAVES, OUT, PREV, ROOT, read, sha, put_once, stamp
import sys
sys.path.insert(0, str(WAVES))
from replay import BASE

VERSION = "v38"
PLAN = "8f76c7b6590d837c77453fb2cf7d837af76311ccafb5b5c2a0733c4ebce34df5"
METHODS = [BASE, *(WAVES / ("v%d.py"%v) for v in (35,36,37,38))]
SOURCES = [*METHODS, *(WAVES / s for s in ("replay.py","rest.py","score.py","paired.py",
    "eligibility.py","selection.md","plan.json","v38_selection.json","audit.py","diagnostic.py")),
    HERE / "reserved.json", HERE / "reserve.py", HERE / "lock.py", HERE / "run_primary.py"]


def source_hashes():
    return {str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in SOURCES}


def check():
    lock = read(HERE / "locked.json")
    assert lock["source_hashes"] == source_hashes()
    assert lock["version"] == VERSION
    assert sha((HERE / "reserved.json").read_bytes()) == PLAN
    return lock


def freeze():
    from eligibility import evaluate, GROUPS
    result = evaluate(VERSION)
    assert result == read(WAVES / "v38_selection.json") and result["eligible"]
    assert all(x["early_failure_delta"] > 0 for x in result["without_one_scene"])
    assert sha((HERE / "reserved.json").read_bytes()) == PLAN
    assert not (OUT / VERSION).exists() and not (PREV / VERSION / "C").exists()
    hashes = source_hashes()
    for group in GROUPS:
        for v in (35,36,37,38):
            src = "v%d.py" % v
            saved = PREV / ("v%d"%v) / group
            assert sha((saved/src).read_bytes()) == sha((WAVES/src).read_bytes())
    OUT.mkdir(exist_ok=True,parents=True)
    snapshot = OUT / "source"
    snapshot.mkdir(exist_ok=True)
    for path in SOURCES:
        (snapshot / path.name).write_bytes(path.read_bytes())
    record = dict(locked=stamp(), version=VERSION, source_hashes=hashes,
                  model="Qwen3.8-27B-FP8",temperature=0,seed=2,navigation_seed=100,
                  gpu=[4,6],clients_per_card=3,cache_from=[],
                  primary="OpenNav100 C, same 25 paired routes, 50 captures, old aggregate disclosed",
                  additional="100 reserved RxR English Guide StreamVLN captures, separate",
                  endpoints=["failure coverage","successful routes with an alert","first alarm before a proposed STOP"],
                  levels=dict(strict=2,broad=1), aggregation="once per trajectory and threshold",
                  diagnostic="geodesic distance to closest route reference > 2m, only after replay",
                  retries="retry incomplete model calls, no repeated scored cases",
                  development_checks=result["checks"])
    put_once(HERE / "locked.json",record)
    print(check()["locked"], VERSION)


if __name__ == "__main__":
    freeze()

