"""Offline audit of the frozen v001 sample. Never imported by the monitor."""
import csv
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
PREV = OUT.parent / "run_20261216_evo_v001_01"
REF = "run_20261215_moon_mia_01"


def main():
    frozen = json.loads((OUT/"v001_diagnosis.json").read_bytes())
    src = {x["key"]:x for x in json.loads((PREV/"cases.json").read_bytes())}
    with (HERE.parent / REF / "paired.csv").open(encoding="utf-8-sig") as f:
        truth = {x["backbone"]+"-"+x["episode_id"]:x for x in csv.DictReader(f)}
    distances = json.loads((OUT.parent / REF / "distances.json").read_bytes())
    rows = []
    jobs = Counter()
    for key, item in frozen["done"].items():
        folder = PREV/"attempts"/item["attempt"]
        result = json.loads((folder/"result.json").read_bytes())
        records = result["reviews"]
        moves = src[key]["actions"]
        jobs.update(job for job,_ in result["calls"])
        distances_m = distances[key]["distances"]
        conflicts = [r for r in records if r["verdict"] == "conflict"]
        first = conflicts[0] if conflicts else None
        metrics = Counter()
        for ix, r in enumerate(records):
            end = r["observed_at"]
            if r["verdict"] != "conflict":
                continue
            refs = r["evidence"]
            fresh = moves[max(0, r["first"]-1):end]
            no_fwd = 1 not in fresh
            ended_turn = end > 0 and moves[end-1] in (2,3)
            lacks_pair = 1 not in moves[min(refs):max(refs)]
            later_ok = any(x["verdict"]=="consistent" for x in records[ix+1:])
            metrics["turn_only_windows"] += int(no_fwd)
            metrics["no_pair_windows"] += int(lacks_pair)
            if r is first:
                metrics.update(first_no_forward=int(no_fwd), first_ends_turn=int(ended_turn),
                       first_no_pair=int(lacks_pair), first_one_frame=int(len(refs)==1),
                       first_later_consistent=int(later_ok), first_at_stop=int(r["reason"]=="stop"),
                       first_over_2m=int(distances_m[end]>2), first_before_any_forward=int(1 not in moves[:end]))
        events = [json.loads(l) for l in (folder/"events.jsonl").open()]
        contexts = [e for e in events if e["kind"]=="inference" and e["job"]=="monitor"]
        metrics["carried_negative"] = sum(bool(e["input"]["rejected"]) for e in contexts)
        metrics["last_confirmed"] = sum(c["status"]=="confirmed" for c in
                                       [e for e in events if e["kind"]=="progress"][-1]["clauses"])
        metrics["no_recent_pair_shown"] = sum(
            e["frames"][-1]>0 and e["frames"][-1]-1 not in e["frames"] for e in contexts)
        row = dict(key=key,success=int(truth[key]["success"]),spl=float(truth[key]["spl"]),
                   ever_over_2m=int(max(distances_m)>2),reviews=len(records),conflicts=len(conflicts),
                   uncertain=sum(r["verdict"]=="uncertain" for r in records),
                   strict=int(first is not None),broad=int(item["broad"] is not None),
                   first_strict=item["strict"],first_broad=item["broad"],
                   early_broad=int(item["broad"] is not None and item["broad"]<=5),
                   first_reason=first["reason"] if first else "",clauses=result["clauses"],
                   ignored=result["ignored_updates"],**metrics)
        rows.append(row)
    with (HERE/"v001_audit.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)
    print(frozen["updated"], jobs)
    for group in ["all",1,0]:
        subset = [r for r in rows if group=="all" or r["success"]==group]
        print(group,len(subset),{k:sum(r.get(k,0) for r in subset) for k in rows[0]
                                if k not in ("key","success","first_reason","first_strict","first_broad")})
    for name in ("asena","streamvln"):
        sub=[r for r in rows if r["key"].startswith(name)]
        print(name,len(sub),sum(r["success"] for r in sub),sum(r["spl"] for r in sub)/len(sub))
        for g in (1,0):
            grp=[r for r in sub if r["success"]==g]
            print(g,len(grp),sum(r["strict"] for r in grp),sum(r["broad"] for r in grp))
    print("never >2, strict",sum(not r["ever_over_2m"] for r in rows),
        sum(not r["ever_over_2m"] and r["strict"] for r in rows))

if __name__ == "__main__":
    main()
