"""Offline, blinded local attribution. This module is not imported by the controller."""
import json
from collections import Counter, defaultdict
from statistics import mean, median

from .memory import evidence, text, uniform


def read(path):
    return json.loads(path.read_bytes())


class BlindedClip:
    def __init__(self, images, log):
        self.images, self.log = images, log

    def image(self, i):
        return self.images / f"{i:04d}.png"

    def event(self, kind, **row):
        self.log.write(json.dumps(dict(kind=kind, **row), ensure_ascii=False)+"\n")


def attribute(decision, instruction, rows, judge, clip):
    """Show observations, actual actions and locked question only, then assign actor."""
    start, end = decision["effective_at"], decision["until"]
    target = decision["target"]
    if target is None:
        return dict(outcome="ineligible")
    if len(rows) <= end or not 0 <= start <= end:
        raise ValueError("Missing action records")
    anchors = uniform([i for i in decision.get("support", decision["evidence"]) if i < start], 2)
    # Overlap the last two frames so that doorway crossings at chunk edges can be checked.
    previous = None
    for left in range(start, end, 4):
        right = min(end, left+5)
        ids = anchors + list(range(left, right+1))
        payload = dict(instruction=instruction, target=target, start=start, previous=previous,
                       actions=[dict(frame=i, action=rows[i]["executed"])
                                for i in range(left+1, right+1)])
        response = judge("judge", payload, ids, clip)
        outcome = response["outcome"]
        previous = text(response["fact"])
        if outcome == "unknown":
            if right == end:
                break
            continue
        at = response["at"]
        cited = evidence(response["evidence"], ids)
        if (outcome not in ("pass", "fail") or type(at) is not int or not start < at <= right
                or at not in cited or at < left):
            raise ValueError("Judge must identify a visible executed action")
        actor = rows[at]["actor"]
        if actor not in ("expert", "external"):
            raise ValueError("Unattributed action")
        if actor == "external" and outcome == "pass":
            outcome = "external"
        return dict(outcome=outcome, actor=actor, at=at, evidence=cited, fact=previous)
    return dict(outcome="unknown")


def score_local(folder, result, judge, log):
    rows = []
    with (folder / "events.jsonl").open() as f:
        for line in f:
            event = json.loads(line)
            if event["kind"] == "observation":
                if event["frame"] != len(rows):
                    raise ValueError("Noncontiguous observations")
                rows.append(event)
    clip = BlindedClip(folder / "rgb", log)
    judged = []
    for d in result["decisions"]:
        answer = attribute(d, result["instruction"], rows, judge, clip)
        judged.append(dict(prefix=d["prefix"], option=d["option"], target=d["target"],
                           frame=d["effective_at"], **answer))
    return judged


def aggregate(results):
    if not results:
        return {"scored": 0}
    successes = sum(r["success"] for r in results)
    times = sorted(r["seconds"] for r in results)
    delays = [d["effective_at"] - d["observed_at"] for r in results
              for d in r["decisions"] if d["option"] != "A"]
    return dict(scored=len(results), successes=successes, sr=successes/len(results),
                mean_spl=mean(r["spl"] for r in results),
                median_seconds=median(times), p95_seconds=times[(95*len(times)-1)//100],
                median_review_to_takeover_frames=median(delays) if delays else None,
                mean_cost={key: mean(r[key] for r in results) for key in
                           ("steps", "external_moves", "probes", "native_calls", "model_calls", "seconds")},
                zero_move=sum(r["zero_move"] for r in results),
                takeovers=sum(r["takeovers"] for r in results),
                repeated=sum(r["takeovers"] > 1 for r in results),
                unassisted_failure=sum(not r["success"] and not r["takeovers"] for r in results))


def bounds(outcome):
    return {"pass": (1, 1), "fail": (0, 0), "external": (0, 0), "unknown": (0, 1)}[outcome]


def paired_gain(rows):
    """Equal scene weights after within-route averaging. Bounds are not confidence limits."""
    scenes = defaultdict(lambda: defaultdict(list))
    for scene, route, base, candidate in rows:
        if not base["target"]:
            continue
        if any(base[k] != candidate[k] for k in ("prefix", "target", "frame")):
            raise ValueError("Incompatible paired outcomes")
        a, b = bounds(base["outcome"]), bounds(candidate["outcome"])
        scenes[scene][route].append((b[0]-a[1], b[1]-a[0]))
    if not scenes:
        return {"eligible": 0}
    def avg(intervals):
        return [mean(x) for x in zip(*intervals)]
    by_scene = {s: avg([avg(x) for x in routes.values()]) for s, routes in scenes.items()}
    return dict(eligible=sum(len(x) for group in scenes.values() for x in group.values()),
                routes=sum(map(len, scenes.values())), by_scene=by_scene,
                delta_bounds=avg(by_scene.values()))


def load_results(run):
    launch = read(run / "launch.json")
    pairs = launch["mode"] == "pairs"
    results = defaultdict(dict)
    for folder in sorted(run.glob("episode-*")):
        for path in folder.glob("*/result.json" if pairs else "result.json"):
            row = read(path)
            label = row["branch"] or row["mode"]
            key = (row["episode_id"], row["seed"])
            if (key in results[label] or row["episode_id"] not in launch["ids"]
                    or folder.name != "episode-"+row["episode_id"]
                    or any(row[k] != launch[k] for k in
                    ("expert", "seed", "budget", "mode", "version"))):
                raise ValueError("Duplicate or incompatible score")
            results[label][key] = (path.parent, row)
    return launch, results


def comparison(current, reference):
    pairs = []
    for key, (_, row) in current.items():
        if key not in reference:
            raise ValueError(f"No matched reference for {key}")
        baseline = reference[key][1]
        if any(row[k] != baseline[k] for k in ("scene", "instruction", "budget", "expert")):
            raise ValueError("Incompatible reference protocol")
        if row["mode"] == "pairs":
            a, b = row["decisions"][0], baseline["decisions"][0]
            if a["prefix"] != b["prefix"] or a["target"] != b["target"]:
                raise ValueError("Mismatched decision prefix")
        pairs.append((row, baseline))
    return dict(reference=aggregate([b for _, b in pairs]),
                rescued=sum(a["success"] > b["success"] for a, b in pairs),
                harmed=sum(a["success"] < b["success"] for a, b in pairs))


def local_stats(items):
    counts = Counter(item["outcome"] for item in items)
    n = sum(counts.values())-counts["ineligible"]
    return dict(outcomes=dict(counts), eligible=n,
                autonomous_bounds=[counts["pass"]/n, (counts["pass"]+counts["unknown"])/n] if n else None)


def report(run, baseline=None, judge=None, log=None):
    launch, data = load_results(run)
    reference = data.get("A")
    if baseline:
        base_launch, native = load_results(baseline)
        if (launch["mode"] != "online" or base_launch["mode"] != "native"
                or launch["benchmark"] != base_launch["benchmark"]):
            raise ValueError("Supply matching online and native runs")
        reference = native["native"]
    summary, detail = {}, {}
    for label, rows in data.items():
        stats = aggregate([r for _, r in rows.values()])
        if reference is not None and label != "A":
            stats.update(comparison(rows, reference))
        if judge:
            scores = {eid: score_local(folder, r, judge, log) for (eid, _), (folder, r) in rows.items()}
            detail[label] = scores
            items = [j for js in scores.values() for j in js]
            stats.update(local_stats(items))
            for kind in ("route", "stop"):
                stats[kind] = local_stats(j for j in items if j["target"] and j["target"]["kind"] == kind)
        summary[label] = stats
    if judge and "A" in data:
        for label, rows in data.items():
            if label != "A":
                summary[label]["gain"] = paired_gain([
                    (r["scene"], eid, detail["A"][eid][0], detail[label][eid][0])
                    for (eid, _), (_, r) in rows.items()])
    return dict(requested=len(launch["ids"]), results=summary, judgements=detail)
