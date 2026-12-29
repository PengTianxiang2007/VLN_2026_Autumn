"""Score, audit and evolve successive workspaces for the same 20 routes."""
from datetime import datetime, timezone
import functools
import json
import os
from pathlib import Path
import shutil
from statistics import mean
import tempfile
import time
from types import SimpleNamespace

from codex_agent import BINARY, EFFORT, MODEL, now, run_codex, spec
from prepare import COHORT, ROUNDS, HERE, OUT, ROOT, digest, read, save
from workspace import ABOUT, MEMORY_TOOLS, TEXT, bank_hash, control, files, memory_call


def version(n):
    return OUT / "banks" / f"W{n}"


def initial_bank():
    path = version(0)
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        stage = Path(tempfile.mkdtemp(prefix=".W0-", dir=path.parent))
        (stage / "files/notes").mkdir(parents=True)
        (stage / "files/notes/shared.md").write_text(
            "Use the current instruction, front observation and experienced frames to correct a deviation. "
            "Return control with a remaining instruction when the robot is on the correct branch.\n")
        save(stage / "revision.json", dict(version=0, sha256=bank_hash(stage / "files"), created=now()))
        stage.rename(path)


def interventions(attempt):
    rows = []
    for folder in sorted(attempt.glob("intervention_*")):
        start = folder / "entered.json"
        if not start.exists():
            continue
        row = read(start)
        end = folder / "completed.json"
        if end.exists():
            row.update(read(end), start_global_frame=row["global_frame"], started=row["at"])
        else:
            actions = attempt / "actions.jsonl"
            last = row["global_frame"]
            if actions.exists():
                for line in actions.read_text().splitlines():
                    try:
                        last = json.loads(line)["frame_id"]
                    except ValueError:
                        pass
            row.update(moves=max(0, last - row["global_frame"]), started=row["at"])
        row.pop("instruction", None)
        rows.append(row)
    return rows


def timing(attempt):
    began = attempt / "placement.json"
    if not began.exists():
        return None
    end = next((attempt / n for n in ("result.json", "error.json", "interrupted.json")
                if (attempt / n).is_file()), None)
    start = began.stat().st_mtime
    finish = end.stat().st_mtime if end is not None else time.time()
    return dict(attempt=attempt.name, start=start, end=finish, seconds=max(0., finish-start))


def verify(row, result):
    if (result["case"], result["episode_id"], result["seed"], result["original"]) != (
            row["case"], row["episode_id"], 100, row["baseline"]):
        raise ValueError("Mismatched paired result: " + row["case"])
    if result["success"] not in (0, 1) or not 0 <= result["spl"] <= 1.000001:
        raise ValueError("Invalid Habitat score")


def finalize(directory, attempt, row):
    result = read(attempt / "result.json")
    verify(row, result)
    segments = [t for a in sorted(directory.glob("attempt_*")) for t in [timing(a)] if t]
    handles = interventions(attempt)
    if not handles or not all("calls" in h for h in handles):
        raise ValueError("Missing completed recovery intervention")
    score = dict(result, attempt=attempt.name, full_control=row["full_control"],
                 interventions=handles, total_agent_moves=sum(h["moves"] for h in handles),
                 recovery_s=segments[-1]["seconds"], elapsed_including_interruptions_s=segments[-1]["end"]-segments[0]["start"],
                 attempt_times=segments)
    save(directory / "score.json", score)
    return score


def metrics(rows):
    rows = list(rows)
    return dict(successes=int(sum(x["success"] for x in rows)), scored=len(rows),
                sr=mean(x["success"] for x in rows) if rows else None,
                mean_spl=mean(x["spl"] for x in rows) if rows else None)


def report(round_dir, cases, phase, active=None):
    results = []
    for row in cases:
        path = round_dir / row["case"] / "score.json"
        if path.exists():
            score = read(path)
            verify(row, score)
            results.append(score)
    number = int(round_dir.name.split("_")[1])
    status = dict(round=number, bank=f"W{number-1}",
                  phase=phase, updated=now(), active=active, results=results,
                  current=metrics(results), full_control=metrics(s["full_control"] for s in results),
                  original=metrics(s["original"] for s in results))
    paired_rounds = {}
    for earlier in range(1, status["round"] + 1):
        paired = []
        for result in results:
            previous = read(OUT / f"round_{earlier}" / result["case"] / "score.json")
            if (previous["episode_id"], previous["seed"]) != (result["episode_id"], result["seed"]):
                raise ValueError("Historical score does not match episode and seed")
            paired.append(previous)
        paired_rounds[f"W{earlier - 1}"] = metrics(paired)
    status["paired_rounds"] = paired_rounds
    save(round_dir / "summary.json", status)
    save(OUT / "status.json", {k:v for k,v in status.items() if k != "results"})
    return status


def evolve(number, round_dir, cases, *, model=MODEL, effort=EFFORT, from_start=False, **codex_options):
    previous, target = version(number-1), version(number)
    source_hash = bank_hash(previous / "files")
    rows = [read(round_dir / c["case"] / "score.json") for c in cases]
    for c,s in zip(cases,rows):
        verify(c,s)
    basis = {c["case"]: digest(round_dir / c["case"] / "score.json") for c in cases}
    if len(basis) != COHORT:
        raise ValueError(f"Expected {COHORT} distinct formal scores before updating memory")
    if target.exists():
        meta = read(target / "revision.json")
        if (meta["parent"],meta["scores"],meta["sha256"]) != (source_hash,basis,bank_hash(target / "files")):
            raise RuntimeError("Published revision differs from round inputs")
        return
    stage = Path(tempfile.mkdtemp(prefix=f".W{number}-", dir=target.parent))
    work = stage / "files"
    shutil.copytree(previous / "files", work)
    folders = {s["case"]: round_dir / s["case"] / s["attempt"] for s in rows}
    briefs = []
    artifacts = {}
    for c,s in zip(cases,rows):
        case = c["case"]
        attempt = folders[case]
        input_dir = attempt/"live_input" if from_start else OUT/"inputs"/case
        plan = read(input_dir/"plan.json")
        src = Path(plan["task"]["capture"])
        instruction = read(src / "episode.json")["instruction"]
        evidence = {"actions.jsonl": attempt / "actions.jsonl", "placement.json": attempt / "placement.json"}
        for pattern in ("intervention_*/*.json", "intervention_*/context.jsonl", "intervention_*/skill_calls.jsonl",
                        "streamvln_*/episode.json", "streamvln_*/alarm.json",
                        "streamvln_*/qwen_supervision/events.jsonl", "streamvln_*/qwen_supervision/result.json"):
            for path in attempt.glob(pattern):
                evidence[str(path.relative_to(attempt))] = path
        changed = []
        for name in files(attempt / "workspace"):
            path = attempt / "workspace" / name
            if not (previous / "files" / name).is_file() or path.read_bytes() != (previous / "files" / name).read_bytes():
                evidence["worker/" + name] = path
                changed.append(name)
        if from_start:
            evidence.update({str(p.relative_to(attempt)):p for p in [src/"trace.jsonl", src/"qwen_supervision/events.jsonl",attempt/"first_leg.json"]})
            evidence = {k:v for k,v in evidence.items() if v.is_file()}
        artifacts[case] = evidence
        briefs.append(dict(case=case, instruction=instruction, alarm=plan["handoff_frame"],
                           success=s["success"], spl=s["spl"], final_distance=s["distance"],
                           moves_total=s["moves"], moves_by_agent=s["total_agent_moves"],
                           interventions=[{k:h[k] for k in ("start_global_frame","global_frame","moves","next_instruction")}
                                          for h in s["interventions"]], worker_files=changed))
    save(stage / "evidence.json", briefs)
    approved = []
    def update(name,args):
        if approved:
            raise ValueError("This revision has already been published")
        if name == "publish_bank":
            if bank_hash(work) == source_hash or not args["summary"].strip():
                raise ValueError("Revise the workspace and summarize the evidence before publishing")
            approved.append(args["summary"])
            return {"accepted": True}, []
        if name in ("list_memory", "read_memory", "write_memory"):
            return memory_call(work, name, args)
        case = args["case"]
        if case not in folders:
            raise ValueError("Unknown case")
        if name == "list_evidence":
            return sorted(artifacts[case]), []
        if name == "read_evidence":
            path = artifacts[case].get(args["artifact"])
            if not path or not path.is_file():
                raise ValueError("Artifact unavailable")
            offset = args.get("offset", 0)
            if type(offset) is not int or offset < 0:
                raise ValueError("offset must be a nonnegative character index")
            data = path.read_text()
            return dict(content=data[offset:offset+16000], length=len(data)), []
        if name == "see_frame":
            n = args["frame"]
            if type(n) is not int or n < 0:
                raise ValueError("Invalid global frame")
            image = folders[case] / "frames" / f"{n:05d}.png"
            input_dir = folders[case]/"live_input" if from_start else OUT/"inputs"/case
            plan = read(input_dir/"plan.json")
            if n < 0:
                raise ValueError("Frame must be nonnegative")
            if plan["handoff_frame"] is None or n < plan["handoff_frame"]:
                src = Path(plan["task"]["capture"])
                image = src / json.loads((src / "trace.jsonl").read_text().splitlines()[n])["rgb"]
            if not image.is_file():
                raise ValueError("Frame outside this route")
            return {"frame": n}, [(n,image)]
        raise ValueError(name)

    extra = [spec("list_evidence","List available scored trajectory and worker artifacts.",{"case":TEXT},["case"]),
             spec("read_evidence","Read a page of a trajectory log or worker file.",{"case":TEXT,"artifact":TEXT,
                  "offset":{"type":"integer","minimum":0}},["case","artifact"]),
             spec("see_frame","Inspect a first-person observation from the scored attempt.",
                  {"case":TEXT,"frame":{"type":"integer","minimum":0}},["case","frame"]),
             spec("publish_bank",f"Commit the revision once all {COHORT} outcomes have been considered.",
                  {"summary":TEXT},["summary"])]
    prompt = (f"Improve the shared workspace for round {number+1} of partial handback recovery. "
              f"The same {COHORT} cases restart from their original alarms. Consider successful and failed handbacks, "
              "what StreamVLN did after them, cost and repeated interventions. Review trajectory records and "
              "images as needed. Keep useful previous notes, runnable skills and case-specific routes. Update "
              "notes/shared.md and useful case or skill files. Separate observed outcomes from hypotheses; "
              "never claim an untried action succeeded. Call publish_bank when finished.\n" + ABOUT +
              f"\nAll {COHORT} scored outcomes and handbacks:\n" + json.dumps(briefs,ensure_ascii=False))
    if from_start:
        prompt=prompt.replace("restart from their original alarms","start from their original episode poses with new observations and online alarms; cases without an alarm are scored by native navigation")
    run_codex(stage / "improver", prompt, MEMORY_TOOLS + extra, update, lambda: bool(approved), model=model, effort=effort, **codex_options)
    save(stage / "revision.json",dict(version=number,parent=source_hash,sha256=bank_hash(work),scores=basis,
                                     model=model,effort=effort,created=now(),summary=approved[0]))
    stage.rename(target)


