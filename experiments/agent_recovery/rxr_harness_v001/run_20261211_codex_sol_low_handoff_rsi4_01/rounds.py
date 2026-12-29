"""Score, audit and evolve successive workspaces for the same four routes."""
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
    status = dict(round=int(round_dir.name[-1]), bank=f"W{int(round_dir.name[-1])-1}",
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


def evolve(number, round_dir, cases):
    previous, target = version(number-1), version(number)
    source_hash = bank_hash(previous / "files")
    rows = [read(round_dir / c["case"] / "score.json") for c in cases]
    for c,s in zip(cases,rows):
        verify(c,s)
    basis = {c["case"]: digest(round_dir / c["case"] / "score.json") for c in cases}
    if len(basis) != COHORT:
        raise ValueError("Expected four distinct formal scores before updating memory")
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
        src = Path(read(OUT / "inputs" / case / "plan.json")["task"]["capture"])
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
        artifacts[case] = evidence
        briefs.append(dict(case=case, instruction=instruction, alarm=c["alarm"]["robot_frame"],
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
            plan = read(OUT / "inputs" / case / "plan.json")
            if n < plan["handoff_frame"]:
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
             spec("publish_bank","Commit the revision once all four outcomes have been considered.",
                  {"summary":TEXT},["summary"])]
    prompt = (f"Improve the shared workspace for round {number+1} of partial handback recovery. "
              "The same four cases restart from their original alarms. Consider successful and failed handbacks, "
              "what StreamVLN did after them, cost and repeated interventions. Review trajectory records and "
              "images as needed. Keep useful previous notes, runnable skills and case-specific routes. Update "
              "notes/shared.md and useful case or skill files. Separate observed outcomes from hypotheses; "
              "never claim an untried action succeeded. Call publish_bank when finished.\n" + ABOUT +
              "\nAll four scored outcomes and handbacks:\n" + json.dumps(briefs,ensure_ascii=False))
    run_codex(stage / "improver", prompt, MEMORY_TOOLS + extra, update, lambda: bool(approved))
    save(stage / "revision.json",dict(version=number,parent=source_hash,sha256=bank_hash(work),scores=basis,
                                     model=MODEL,effort=EFFORT,created=now(),summary=approved[0]))
    stage.rename(target)


def evaluate_batch(gpu, config, lane):
    import torch
    import run_rxr_recovery_harness as harness
    from navigation_policy import load_policy
    from core.paths import model_root, resource_root

    # Resolve the upstream relative paths to the offline vision tower and Habitat assets.
    native_cwd = OUT / f"native_work_{gpu}"
    (native_cwd / "google").mkdir(parents=True, exist_ok=True)
    for link, target in ((native_cwd / "data", model_root("streamvln") / "data"),
                         (native_cwd / "google/siglip-so400m-patch14-384",
                          resource_root() / "models/siglip-so400m-patch14-384")):
        if not link.is_symlink():
            link.symlink_to(target, target_is_directory=True)
        if not link.is_dir() or link.resolve() != target.resolve():
            raise RuntimeError("Invalid offline resource: " + str(link))
    os.chdir(native_cwd)

    selection = read(HERE / "selection.json")
    cases = selection["cases"]
    inputs = read(OUT / "inputs.json")
    if len({c["episode_id"] for c in cases}) != COHORT or digest(HERE / "selection.json") != inputs["selection_sha256"]:
        raise RuntimeError("Frozen cohort changed")
    for row in cases:
        for name, checksum in inputs["files"][row["case"]].items():
            if digest(OUT / "inputs" / row["case"] / name) != checksum:
                raise ValueError("Frozen case input changed: " + row["case"])
    def progress(phase, **fields):
        save(OUT / f"lane_{gpu}.json", dict(phase=phase, gpu=gpu, pid=os.getpid(), updated=now(), **fields))

    policy = None
    for number in range(1, ROUNDS + 1):
        rd = OUT / f"round_{number}"
        rd.mkdir(exist_ok=True)
        bank = version(number-1)
        progress("waiting_for_bank", round=number)
        while not (bank / "revision.json").is_file():
            time.sleep(3)
        rev = read(bank / "revision.json")["sha256"]
        if bank_hash(bank / "files") != rev:
            raise RuntimeError("Bank changed after publication")
        for row in cases[lane::2]:
            case = row["case"]
            folder = rd / case
            folder.mkdir(exist_ok=True)
            if (folder / "score.json").exists():
                verify(row, read(folder / "score.json"))
                continue
            previous = sorted(folder.glob("attempt_*"))
            for old in previous:
                if (old / "result.json").exists():
                    finalize(folder,old,row)
                    break
                if not (old / "error.json").exists() and not (old / "interrupted.json").exists():
                    save(old / "interrupted.json",dict(detected=now(), reason="Previous worker exited before scoring"))
            else:
                if policy is None:
                    progress("loading_streamvln", round=number, case=case)
                    policy = load_policy(0,100)
                    from urllib.request import ProxyHandler, build_opener
                    from urllib.error import URLError
                    endpoint = read(config)["endpoint"].replace("/chat/completions", "/models")
                    local = build_opener(ProxyHandler({}))
                    progress("waiting_for_qwen", round=number, case=case)
                    while True:
                        try:
                            with local.open(endpoint, timeout=3) as response:
                                names = [m["id"] for m in json.load(response)["data"]]
                            if read(config)["model"] in names:
                                break
                        except (OSError, URLError, ValueError):
                            pass
                        time.sleep(3)
                for retry in range(2):
                    attempt = folder / f"attempt_{len(previous)+retry+1:03d}"
                    attempt.mkdir()
                    work = attempt / "workspace"
                    shutil.copytree(bank / "files", work)
                    save(attempt / "bank.json",dict(round=number,version=number-1,sha256=rev))
                    progress("running", round=number, case=case, attempt=attempt.name, started=now())
                    args = SimpleNamespace(case=OUT/"inputs"/case,output=attempt,gpu=gpu,model=MODEL,effort=EFFORT,
                                           handoff_supervision=config,keep_streamvln=False,resume_first_handoff=None,
                                           responses_endpoint=None,resident_policy=policy,codex_launcher=str(BINARY),
                                           handoff_controller=functools.partial(control,work=work))
                    try:
                        harness.run(args,None)
                        finalize(folder,attempt,row)
                        break
                    except Exception as exc:
                        save(attempt / "error.json",dict(type=type(exc).__name__,message=str(exc),at=now()))
                        if retry or (attempt / "result.json").exists():
                            progress("technical_interruption", round=number, case=case, attempt=attempt.name)
                            raise
                    finally:
                        policy.model.reset_for_env(0)
                        torch.cuda.empty_cache()
        progress("lane_scored", round=number)
    progress("completed", round=ROUNDS)
