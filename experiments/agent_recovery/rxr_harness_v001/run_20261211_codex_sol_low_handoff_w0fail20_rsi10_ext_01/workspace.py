"""Private worker files, shared bank revisions and native-tool JavaScript skills."""
import hashlib
import json
from pathlib import Path
import re

from codex_agent import log, now, run_codex, spec
from prepare import save

TEXT = {"type": "string"}
FILE = re.compile(r"(notes|cases)/[A-Za-z0-9_-]+\.md|skills/[A-Za-z0-9_-]+\.js")
ABOUT = """Your private workspace begins as a copy of this round's shared bank.
Use read_memory/write_memory for notes/*.md, cases/<case>.md and skills/*.js.
A JavaScript skill defines function plan(state, args) returning an ordered JSON
array of {tool, arguments} calls to observe, get_past_frame, read_checkpoints,
step or handoff. state contains the current local frame, remaining budget,
instruction and frozen checkpoints. run_skill executes this plan with the live
tools. Inspect returned images before further decisions. You may keep case-
specific routes and useful action sequences as well as reusable skills."""
MEMORY_TOOLS = [
    spec("list_memory", "List the files in your working copy."),
    spec("read_memory", "Read one note, case record or executable skill.", {"path": TEXT}, ["path"]),
    spec("write_memory", "Create or replace a note, case record or executable skill.",
         {"path": TEXT, "content": TEXT}, ["path", "content"]),
]


def files(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def bank_hash(root):
    h = hashlib.sha256()
    for name in files(root):
        h.update(name.encode() + b"\0" + hashlib.sha256((root / name).read_bytes()).digest())
    return h.hexdigest()


def memory_call(root, name, args):
    if name == "list_memory":
        return files(root), []
    path = args.get("path", "")
    if not FILE.fullmatch(path):
        raise ValueError("Use notes/NAME.md, cases/CASE.md or skills/NAME.js")
    dest = root / path
    if name == "read_memory":
        return dest.read_text(), []
    if name == "write_memory":
        content = args["content"]
        if not isinstance(content, str) or not content.strip() or len(content) > 64000:
            raise ValueError("Provide 1–64000 characters of file content.")
        if path.startswith("skills/"):
            compile_skill(content)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(".tmp")
        tmp.write_text(content)
        tmp.replace(dest)
        return {"saved": path}, []
    raise ValueError("Unknown workspace tool: " + name)


def compile_skill(source):
    import quickjs
    vm = quickjs.Context()
    vm.set_memory_limit(12 << 20)
    vm.set_time_limit(0.35)
    try:
        vm.eval(source)
        if not vm.eval("typeof plan === 'function'"):
            raise ValueError("Define function plan(state, args)")
    except quickjs.JSException as exc:
        raise ValueError(str(exc)) from exc
    return vm


def plan_skill(work, path, state, arguments):
    import quickjs
    if not re.fullmatch(r"skills/[A-Za-z0-9_-]+\.js", path):
        raise ValueError("Select a skills/*.js file")
    vm = compile_skill((work / path).read_text())
    vm.set("input_json", json.dumps([state, arguments]))
    try:
        calls = json.loads(vm.eval("JSON.stringify(plan(...JSON.parse(input_json)))"))
    except (TypeError, quickjs.JSException) as exc:
        raise ValueError("Skill must return a JSON array of calls: " + str(exc)) from exc
    if not isinstance(calls, list) or not 1 <= len(calls) <= 32:
        raise ValueError("Skill must return 1 to 32 public robot calls")
    for call in calls:
        if (not isinstance(call, dict) or set(call) != {"tool", "arguments"} or
            call["tool"] not in ("observe", "read_checkpoints", "get_past_frame", "step", "handoff") or
            not isinstance(call["arguments"], dict)):
            raise ValueError("Unexpected skill call")
    return calls


def control(view, prompt, folder, work, **codex_options):
    from core.recovery_harness import TOOLS, dispatch
    case = view.checkpoints["case"]
    start = view.frame
    real_start = view.robot.frame
    save(folder / "entered.json", dict(at=now(), global_frame=real_start, local_frame=start,
         instruction=prompt, remaining=view.remaining))
    native = [dict(type="function", name=t["function"]["name"], description=t["function"]["description"],
                   inputSchema=t["function"]["parameters"], deferLoading=False) for t in TOOLS]
    native += [spec("handoff", "Return control now with the remaining navigation instruction.",
                    {"instruction": TEXT}, ["instruction"]),
               spec("run_skill", "Execute a saved JavaScript skill. Pass its arguments as a JSON object string.",
                    {"path": TEXT, "arguments_json": TEXT}, ["path", "arguments_json"])]
    ended = lambda: bool(view.next_instruction or view.finished)
    def robot_call(name, args):
        if ended():
            raise ValueError("Control has already returned or the episode has ended")
        if name == "handoff":
            instruction = args["instruction"]
            if not isinstance(instruction, str) or not instruction.strip():
                raise ValueError("Provide a nonempty remaining instruction")
            view.next_instruction = instruction.strip()
            return dict(control="StreamVLN", frame_id=view.frame), []
        return dispatch(view, name, args)

    def tool(name, args):
        if name in ("list_memory", "read_memory", "write_memory"):
            return memory_call(work, name, args)
        if name != "run_skill":
            return robot_call(name, args)
        calls = plan_skill(work, args["path"], dict(view.status(), instruction=prompt, checkpoints=view.checkpoints),
                           json.loads(args["arguments_json"]))
        result, images = [], []
        for call in calls:
            status, photos = robot_call(call["tool"], call["arguments"])
            result.append(status)
            images.extend(photos)
            log(folder / "skill_calls.jsonl", dict(skill=args["path"], call=call, result=status))
            if ended() or view.remaining == 0:
                break
        return result, images

    notes = []
    for path in ("notes/shared.md", f"cases/{case}.md"):
        if (work / path).exists():
            notes.append(f"{path}\n{(work / path).read_text()}")
    message = (f"Case {case}. You control the corrective intervention.\n{prompt}\n\n{ABOUT}\n"
               f"Available files: {files(work)}\n" + "\n".join(notes) +
               "\nRead applicable skills and notes. When handing off call handoff, then end this turn. "
               "At the shared movement limit report exhaustion or declare arrival if appropriate.")
    count = run_codex(folder, message, native + MEMORY_TOOLS, tool, lambda: ended() or view.remaining == 0, **codex_options)
    save(folder / "completed.json", dict(at=now(), moves=view.frame-start, global_frame=view.robot.frame,
         remaining=view.remaining, next_instruction=view.next_instruction, calls=count))
    return count
