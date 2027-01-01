"""Export matched scores from local outputs or verify the published CSV offline."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[3] / "outputs" / HERE.relative_to(HERE.parents[2])
FIELDS = ["group", "episode_id", "scene", "native_success", "native_spl", "ours_success", "ours_spl"]


def read(path):
    return json.loads(path.read_bytes())


def collect(group, meta, native):
    if native and group == "asena_open100":
        ref = read(HERE / "asena_native_open100.json")
        assert (ref["seed"], ref["budget"], ref["expert"]) == (100, 500, "asenavln")
        rows = ref["episodes"]
        for eid, row in rows.items():
            assert all(row[key] == meta[eid][key] for key in ("instruction", "scene"))
    else:
        name = group.replace("_", "_native_", 1) if native else group
        rows = {}
        for path in (OUT / name / "episodes").glob("*/scored.json"):
            row = read(path)["result"]
            eid = path.parent.name
            assert row["episode_id"] == eid and row["scene"] == meta[eid]["scene"]
            assert hashlib.sha256(row["instruction"].encode()).hexdigest() == meta[eid]["instruction"]
            assert (row["seed"], row["budget"]) == (100, 500)
            assert row["mode"] == ("native" if native else "online")
            assert row["expert"] == ("asenavln" if group.startswith("asena") else "streamvln")
            rows[eid] = row
    assert rows.keys() == meta.keys()
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", action="store_true", help="Create new CSV from local scores")
    export = parser.parse_args().export
    path = HERE / "paired.csv"
    if export:
        summary = read(OUT / "summary.json")
        assert (OUT / "done").exists() and read(OUT / "status.json")["scored"] == 1500
    else:
        with path.open(newline="") as f:
            data = list(csv.DictReader(f))
        assert len(data) == 800
    output = []
    for task, dataset, n in [("open100", "opennav100", 100), ("rxr300", "rxr", 300)]:
        meta = read(HERE / (dataset + ".json"))
        assert len(meta) == n
        for model in ("stream", "asena"):
            group = model + "_" + task
            if export:
                a, b = (collect(group, meta, native) for native in (True, False))
                rows = [[group, i, m["scene"], a[i]["success"], a[i]["spl"],
                         b[i]["success"], b[i]["spl"]] for i, m in meta.items()]
            else:
                rows = [[group, r["episode_id"], r["scene"], int(r["native_success"]),
                         float(r["native_spl"]), int(r["ours_success"]), float(r["ours_spl"])]
                        for r in data if r["group"] == group]
            assert len(rows) == n and {r[1]: r[2] for r in rows} == {i: m["scene"] for i, m in meta.items()}
            output.extend(rows)
            print(group, n)
            for key, j in [("native", 3), ("ours", 5)]:
                assert all(r[j] in (0, 1) and 0 <= r[j+1] <= 1 for r in rows)
                wins = sum(r[j] for r in rows)
                spl = sum(r[j+1] for r in rows) / n
                if export:
                    ref = summary[group][key]
                    assert (n, wins) == (ref["n"], ref["success"]) and math.isclose(spl, ref["spl"])
                print(key, wins, f"SR {wins/n:.2%} SPL {spl:.2%}")
            print("rescued", sum(r[5] > r[3] for r in rows), "harmed", sum(r[5] < r[3] for r in rows))
    if export:
        with path.open("x", newline="") as f:
            csv.writer(f, lineterminator="\n").writerows([FIELDS, *output])


if __name__ == "__main__":
    main()
