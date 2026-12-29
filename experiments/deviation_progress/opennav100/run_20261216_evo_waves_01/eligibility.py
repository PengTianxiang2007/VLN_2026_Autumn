"""Development-only selection. No TEST or C argument is accepted here."""
from collections import Counter
import hashlib
import json
import sys

from score import D, O, summaries, read
from paired import load

GROUPS = ("A","B","long","rest")
PROTOCOL = "ae8cccdd09462270a1cfcc3d0353f992a5ca8e2f0b4e9e07d8e13bada486950f"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cohort(version):
    rows = {}
    for g in GROUPS:
        part = load(g, version)
        assert not part.keys() & rows.keys()
        manifest = read(O / version / g / "manifest.json")
        assert manifest["inputs"] == sha(O / (g + ".json"))
        assert set(manifest["keys"]) == set(part)
        if version != "v32":
            assert manifest["sources"][version + ".py"] == sha(D / (version + ".py"))
        rows.update(part)
    assert len(rows) == 150 and len(set(r["episode"] for r in rows.values())) == 75
    assert set(Counter(r["episode"] for r in rows.values()).values()) == {2}
    return rows


def early(rows, success):
    return sum(r["strict_early"] for r in rows if r["success"] == success)


def evaluate(v):
    assert sha(D / "selection.md") == PROTOCOL
    baseline, candidate = cohort("v31"), cohort(v)
    assert baseline.keys() == candidate.keys()
    assert all(baseline[k][name] == candidate[k][name] for k in baseline
               for name in ("episode","scene","expert","seed","spl","success","terminal"))
    rows = list(candidate.values())
    report = summaries(rows)
    strict, broad = report[:2]
    assert strict["failures"] == 60 and strict["success"] == 90
    checks = dict(
        strict_coverage = strict["fail_alarm"] * 100 >= 75 * strict["failures"],
        strict_success = strict["success_alarm"] * 100 <= 15 * strict["success"],
        strict_early = strict["fail_early"] * 100 >= 40 * strict["failures"],
        strict_early_success = strict["success_early"] * 100 <= 10 * strict["success"],
        broad_coverage = broad["fail_alarm"] * 100 >= 85 * broad["failures"],
        broad_success = broad["success_alarm"] * 100 <= 45 * broad["success"],
        cost = strict["calls"] * 2 <= 3 * sum(x["calls"] for x in baseline.values()))
    for row in report[2:]:
        if row["mode"] == "strict":
            checks[row["expert"] + "_coverage"] = 100 * row["fail_alarm"] >= 60 * row["failures"]
            checks[row["expert"] + "_success"] = 100 * row["success_alarm"] <= 25 * row["success"]
    sensitivity = []
    for scene in sorted(set(r["scene"] for r in rows)):
        subset = [r for r in rows if r["scene"] != scene]
        old = [baseline[r["key"]] for r in subset]
        delta = [early(subset, x) - early(old, x) for x in (0,1)]
        sensitivity.append(dict(omitted=scene,n=len(subset),early_failure_delta=delta[0],
                                early_success_delta=delta[1]))
    return dict(version=v,protocol=PROTOCOL,checks=checks,eligible=all(checks.values()),
                all_development=report,without_one_scene=sensitivity)


if __name__ == "__main__":
    for v in sys.argv[1:]:
        summary = evaluate(v)
        print(v,[name for name,passes in summary["checks"].items() if not passes])
        print("omitting one scene",[(row["early_failure_delta"],row["early_success_delta"])
                                    for row in summary["without_one_scene"]])
        target = D / (v + "_selection.json")
        if target.exists():
            assert read(target) == summary
        else:
            target.write_text(json.dumps(summary, indent=2) + "\n")

