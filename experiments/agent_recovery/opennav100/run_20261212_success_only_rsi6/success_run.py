"""Resumable OpenNav100 rounds with a success-only evidence boundary for the Improver."""
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import ExitStack
import argparse
import fcntl
import signal
from functools import partial
import json
from pathlib import Path
import shutil
import sys
import tempfile
import traceback

from success_evidence import POLICY, build_review

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "run_20261212_terra_fast_rsi6"))
import fast_run as terra
from fast_run import full, queue, read, rounds, save
from codex_agent import now, run_codex, spec
from workspace import TEXT, bank_hash
from memory_bank import Editor, WRITER_TOOLS
from recovery_memory import control

# Spawned workers must also point at this experiment before their initializer runs.
OUT = HERE.parents[3] / "outputs" / HERE.relative_to(HERE.parents[3] / "experiments")
terra.OUT = full.OUT = queue.OUT = rounds.OUT = OUT
queue.control = partial(control, model=queue.MODEL, effort=queue.EFFORT, service_tier=terra.TIER)
# The original, instruction-only W0 (one notes/shared.md, no case or skill files).
CLEAN_W0 = "7be78a9c58137e96010a44f66b879cb64b974a4d939d323828139fde66fee30b"


def check_bank(number):
    path = rounds.version(number)
    meta = read(path / "revision.json")
    if number == 0:
        if meta["sha256"] != CLEAN_W0:
            raise ValueError("Expected the clean OpenNav100 W0")
    elif meta.get("policy") != POLICY or meta["parent"] != read(rounds.version(number-1) / "revision.json")["sha256"]:
        raise ValueError("Incompatible memory lineage")
    if meta["version"] != number or bank_hash(path / "files") != meta["sha256"]:
        raise ValueError("Published memory changed")
    return meta["sha256"]


def prepare_run():
    marker = OUT / "policy.json"
    if not marker.exists():
        if any(p.name != "queue.lock" for p in OUT.iterdir()):
            raise ValueError("Refusing to reuse an unmarked experiment")
        save(marker, dict(policy=POLICY))
    if read(marker)["policy"] != POLICY:
        raise ValueError("Unexpected feedback policy")
    rows = full.prepare()
    check_bank(0)
    for n in range(1, full.ROUNDS):
        if rounds.version(n).exists():
            check_bank(n)
    return rows


def collect(round_dir, rows):
    # Host only. The evaluator retains paired metrics and raw logs for reporting.
    reviews, basis = {}, {}
    for row in rows:
        case = row["case"]
        path = round_dir / case / "score.json"
        score = read(path)
        rounds.verify(row, score)
        reviews[case] = build_review(row, score, path.parent / score["attempt"])
        basis[case] = rounds.digest(path)
    if len(reviews) != rounds.COHORT or len(rows) != rounds.COHORT:
        raise ValueError("Expected one scored attempt per task")
    return reviews, basis


def improve(number, stage, reviews, *, runner=None):
    work = stage / "files"
    briefs = [r.brief for r in reviews.values()]
    save(stage / "evidence.json", briefs)
    editor = Editor(work, number, reviews)
    initial = bank_hash(work)
    published = []

    def dispatch(name, args):
        if published:
            raise ValueError("Already published")
        if name == "publish_bank":
            summary = args["summary"].strip()
            if not summary or bank_hash(work) == initial:
                raise ValueError("Update memory and provide a summary")
            published.append(summary)
            return {"accepted": True}, []
        if name in ("list_evidence", "read_evidence", "see_frame"):
            return reviews[args["case"]].query(name, args)
        return editor.dispatch(name, args)

    index = {"type": "integer", "minimum": 0}
    tools = WRITER_TOOLS + [
        spec("list_evidence", "List action, checkpoint and memory usage documents.", {"case": TEXT}, ["case"]),
        spec("read_evidence", "Read observed actions, checkpoint estimates or memory usage.",
             {"case": TEXT, "artifact": TEXT, "offset": index}, ["case", "artifact"]),
        spec("see_frame", "View an experienced front RGB frame by global frame number.",
             {"case": TEXT, "frame": index}, ["case", "frame"]),
        spec("publish_bank", "Commit the revised workspace.", {"summary": TEXT}, ["summary"]),
    ]
    prompt = (
        f"Improve the shared workspace for round {number+1} of partial handback recovery. "
        f"The same {len(briefs)} cases restart at their original starts with new observations and online alarms. "
        "The only evaluation signal is binary success for the whole episode. It does not label individual "
        "handoffs, frames or proposed routes. Use experienced RGB images, executed actions, instructions "
        "and checkpoint estimates. Do not claim simulator measurements or treat guesses as observations. "
        "trajectory.jsonl gives the action leading to each global frame. Checkpoint frames are local to "
        "each navigation leg. Each intervention's memory_usage.json distinguishes injected and suggested "
        "paths from explicit reads, writes and skill calls. For a skill starting at a and ending at b, "
        "the movements are frames a+1 through b in trajectory.jsonl. A read alone does not prove use. "
        "Check these records for unused helpers, observation-only fallbacks and repeated failures. "
        "Update notes/shared.md (<=2200 characters) with general lessons only. Workers automatically "
        "receive shared.md and their active card, so do not ask them to reread those files. "
        "Use record_case for each intervened case. Keep the best observed successful approach, one "
        "observed failure and one proposal. Superseded cards are archived. Use list_skills and write_skill "
        "to supply a purpose, visual condition and actual argument example for reusable short operations. "
        "A skill defines function plan(state,args) returning an ordered array of {tool,arguments} for "
        "observe, read_checkpoints, get_past_frame, step or handoff. State includes frame_id, remaining, "
        "instruction and checkpoints. Require live confirmation before moving. Retire obsolete scripts. "
        "Supported means executed in at least two successful rounds on that case, not causal proof. "
        "Use write_memory only for notes. Call publish_bank when finished.\n"
        "\nEpisodes and handbacks:\n" + json.dumps(briefs, ensure_ascii=False))
    (runner or run_codex)(stage / "improver", prompt, tools, dispatch, lambda: bool(published),
              model=terra.WRITER, effort="xhigh", service_tier=terra.TIER, launcher=terra.HERE / "codex-astra")
    return published[0]


def summarize(number, rows, *, runner=None):
    rd = OUT / f"round_{number}"
    previous, target = rounds.version(number-1), rounds.version(number)
    source_hash = check_bank(number-1)
    reviews, basis = collect(rd, rows)
    status = rd / "memory_status.json"
    for retry in range(1, 4):
        info = dict(policy=POLICY, bank=target.name, model=terra.WRITER, effort="xhigh",
                    service_tier=terra.TIER, attempt=retry, at=now())
        save(status, dict(info, phase="writing"))
        stage = Path(tempfile.mkdtemp(prefix=f".{target.name}-", dir=target.parent))
        try:
            shutil.copytree(previous / "files", stage / "files")
            summary = improve(number, stage, reviews, runner=runner)
            save(stage / "revision.json", dict(info, version=number, parent=source_hash, scores=basis,
                 sha256=bank_hash(stage / "files"), summary=summary, created=now()))
        except Exception:
            save(status, dict(info, phase="failed", error=traceback.format_exc()))
            if retry == 3:
                raise
            continue
        stage.rename(target)
        save(status, dict(info, phase="published", at=now()))
        return


def main(*, three_lanes=False, wait_for_queue=False, total_rounds=None, max_recovery=20,
         start_bank=0, runner=None, setup=None):
    OUT.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        options = {}
        extra = None
        if three_lanes:
            import third_supervisor as third
            options = dict(navigation_devices=third.NAV_GPUS, recovery_devices=third.RECOVERY_GPUS)
        if wait_for_queue:
            if not three_lanes or read(OUT / "policy.json")["policy"] != POLICY:
                raise ValueError("Prewarming requires an existing v2 run and --three-lanes")
            extra = third.start(stack, OUT, full.RT)
        lock = stack.enter_context((OUT / "queue.lock").open("a"))
        fcntl.flock(lock, fcntl.LOCK_EX if wait_for_queue else fcntl.LOCK_EX | fcntl.LOCK_NB)
        # The target is absolute. Remember an extension across restarts of this run.
        cohort = OUT / "cohort.json"
        previous_target = read(cohort)["rounds"] if cohort.exists() else full.ROUNDS
        if total_rounds is not None and total_rounds < previous_target:
            raise ValueError(f"Cannot shorten the current {previous_target}-round run")
        full.ROUNDS = previous_target if total_rounds is None else total_rounds
        rows = setup() if setup else prepare_run()
        slots = None
        writer = stack.enter_context(ThreadPoolExecutor(max_workers=1))
        for number in range(start_bank + 1, full.ROUNDS+1):
            summary = OUT / f"round_{number}" / "summary.json"
            if summary.exists():
                state = read(summary)
                continue
            if slots is None:
                if three_lanes and extra is None:
                    extra = third.start(stack, OUT, full.RT)
                if extra is not None and extra.poll() is not None:
                    raise RuntimeError("Third supervisor exited before dispatch")
                slots = queue.gpu_pools(stack, max_recovery=max_recovery, **options)
            if rounds.version(number-1).exists():
                check_bank(number-1)
                ready = Future()
                ready.set_result(None)
            else:
                ready = writer.submit(summarize, number-1, rows, runner=runner)
            state = queue.run_round(number, rows, [], slots, total_rounds=full.ROUNDS,
                                    execute=terra.execute, memory_future=ready)
        save(OUT / "status.json", dict(state, phase="completed", policy=POLICY))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--three-lanes", action="store_true", help="Use navigation 2/0/1 and Qwen 7/5/3")
    parser.add_argument("--wait-for-queue", action="store_true", help="Prewarm lane 3 during a two-lane run")
    parser.add_argument("--rounds", type=int, help="Total rounds including completed rounds (default: existing target or 6)")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main(three_lanes=args.three_lanes, wait_for_queue=args.wait_for_queue, total_rounds=args.rounds)
    except Exception:
        save(OUT / "queue_error.json", dict(at=now(), reason=traceback.format_exc()))
        raise
