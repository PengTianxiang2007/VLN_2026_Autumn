"""Success-only Terra session with local handoff continuity and tool-use telemetry."""
import json

from codex_agent import log, now, run_codex, spec
from core.recovery_harness import TOOLS, dispatch
from memory_bank import NOTE_TOOLS, catalog, hints, memory, short
from prepare import read, save
from workspace import TEXT, plan_skill


def prior_handoffs(folder):
    records = []
    for i in range(1, int(folder.name.split("_")[-1])):
        path = folder.parent / f"intervention_{i:02d}" / "handoff_memory.json"
        if path.is_file():
            data = read(path)
            records.append({key: data[key] for key in ("original", "moves", "actions", "progress", "check_next",
                                                       "handed_back") if key in data})
    return records


def control(view, prompt, folder, work, *, navigator="StreamVLN", runner=None, **options):
    case = view.checkpoints["case"]
    start, global_start = view.frame, view.robot.frame
    save(folder / "entered.json", dict(at=now(), global_frame=global_start, local_frame=start,
         instruction=prompt, remaining=view.remaining))
    prior = prior_handoffs(folder)
    registry = catalog(work)
    suggested = hints(registry, case)
    usage = dict(injected=[], suggested=list(suggested), reads=[], writes=[], skills=[])
    actions = []
    notes = []
    for path in ("notes/shared.md", f"cases/{case}.md"):
        if (work / path).is_file():
            usage["injected"].append(path)
            notes.append(f"{path}\n{(work / path).read_text()}")
    if prior:
        notes.append("Earlier handoffs in this attempt, in order. Progress is an estimate. "
                     "Local frame 0 is the last handoff. Diagnose this restart before repeating a correction.\n"
                     + json.dumps(prior, ensure_ascii=False))
    message = (f"Case {case}. You control the corrective intervention.\n{prompt}\n"
               "The active notes and case below are already included. Use list_memory and read_memory "
               "only for missing context. Older cards cases/episode-N_rK.md are archived. "
               "A successful episode does not validate every action. Proposed items are hypotheses. "
               "Supported means used in multiple successful rounds, not proven effective. "
               "Prefer run_skill for a matching operation. Check place, heading and task phase in the live "
               "views before reusing movements. Recheck after each short action group. "
               "Use handoff with a brief observed progress note and what to check on a repeat, then end.\n"
               + "\n".join(notes))
    if suggested:
        message += "\nRelevant skills with example arguments (adapt to live evidence)\n" + "\n".join(suggested.values())

    native = [dict(type="function", name=t["function"]["name"], description=t["function"]["description"],
                   inputSchema=t["function"]["parameters"], deferLoading=False) for t in TOOLS]
    native += [
        spec("handoff", f"Return control. Only instruction goes to {navigator}. Optional progress and check_next "
             "are short notes for a later intervention in this attempt (<=240 characters each).",
             {"instruction": TEXT, "progress": TEXT, "check_next": TEXT}, ["instruction"]),
        spec("run_skill", "Run a matching skill with a JSON object string. Inspect the returned images.",
             {"path": TEXT, "arguments_json": TEXT}, ["path", "arguments_json"]),
    ]

    def ended():
        return bool(view.next_instruction or view.finished)

    def robot_call(name, args):
        if ended():
            raise ValueError("Control already ended")
        if name == "handoff":
            instruction = args["instruction"]
            if not isinstance(instruction, str) or not instruction.strip():
                raise ValueError("Provide a remaining navigation instruction")
            record = dict(moves=view.frame-start, actions="".join(actions),
                          progress=short(args.get("progress", ""), 240, optional=True),
                          check_next=short(args.get("check_next", ""), 240, optional=True),
                          handed_back=instruction.strip()[:500])
            if not prior:
                record["original"] = prompt.split("\nAt frame ", 1)[0][:600]
            save(folder / "handoff_memory.json", record)
            view.next_instruction = instruction.strip()
            return dict(control=navigator, frame_id=view.frame), []
        before = view.frame
        reply = dispatch(view, name, args)
        if name == "step" and view.frame > before:
            actions.append({"forward": "F", "turn_left": "L", "turn_right": "R"}[args["action"]]
                           * (view.frame-before))
        return reply

    def tool(name, args):
        if ended():
            raise ValueError("Control already ended")
        if name in ("list_memory", "read_memory", "write_memory"):
            reply = memory(work, name, args)
            if name != "list_memory":
                usage["reads" if name == "read_memory" else "writes"].append(args["path"])
            return reply
        if name != "run_skill":
            return robot_call(name, args)
        path = args["path"]
        skill = registry.get(path)
        if not skill or skill.get("retired") or (skill["cases"] and case not in skill["cases"]):
            raise ValueError("Unknown, retired or inapplicable skill")
        event = dict(path=path, revision=skill["revision"], start=view.robot.frame, result="failed", tools=[])
        usage["skills"].append(event)
        try:
            parsed = json.loads(args["arguments_json"])
            if not isinstance(parsed, dict):
                raise ValueError("Expected a JSON object")
            state = dict(view.status(), instruction=prompt, checkpoints=view.checkpoints)
            calls = plan_skill(work, path, state, parsed)
            results, images = [], []
            for call in calls:
                result, photos = robot_call(call["tool"], call["arguments"])
                event["tools"].append(call["tool"])
                results.append(result)
                images.extend(photos)
                log(folder / "skill_calls.jsonl", dict(skill=path, call=call, result=result))
                if ended() or view.remaining == 0:
                    break
            if len(results) < len(calls):
                event["result"] = "partial"
            elif set(event["tools"]) == {"observe"}:
                event["result"] = "observe_only"
            else:
                event["result"] = "executed"
            return results, images
        finally:
            event["end"] = view.robot.frame

    try:
        count = (runner or run_codex)(folder, message, native + NOTE_TOOLS, tool,
                          lambda: ended() or view.remaining == 0, **options)
    finally:
        save(folder / "memory_usage.json", usage)
    save(folder / "completed.json", dict(at=now(), moves=view.frame-start, global_frame=view.robot.frame,
         remaining=view.remaining, next_instruction=view.next_instruction, calls=count))
    return count
