"""Bounded case cards and skill metadata for a success-only bank."""
import json
import re

from codex_agent import spec
from prepare import read, save
from workspace import MEMORY_TOOLS, TEXT, files, memory_call

SHARED_LIMIT = 2200
CATALOG = "skills/catalog.json"
DEFAULT_REVIEW = """function plan(state, args) {
  const alarm = state.checkpoints.alarm || {};
  const calls = [{tool:"observe", arguments:{}}, {tool:"read_checkpoints", arguments:{}}];
  const seen = [];
  for (const id of [alarm.A, alarm.B, state.frame_id - 1]) {
    if (Number.isInteger(id) && id >= 0 && id < state.frame_id && !seen.includes(id)) {
      calls.push({tool:"get_past_frame", arguments:{frame_id:id}});
      seen.push(id);
    }
  }
  return calls;
}"""

NOTE_TOOLS = [t for t in MEMORY_TOOLS if t["name"] != "write_memory"] + [
    spec("write_memory", "Create or replace notes/NAME.md. Keep notes/shared.md within 2200 characters.",
         {"path": TEXT, "content": TEXT}, ["path", "content"]),
]
WRITER_TOOLS = NOTE_TOOLS + [
    spec("record_case", "Update one case. observed describes this episode. proposal is an untested next "
         "check. Use empty strings for no observation or to clear the previous proposal. Each <= 420 chars. "
         "Optionally keep an earlier successful approach or retire a conflicting observation.",
         {"case": TEXT, "observed": TEXT, "proposal": TEXT, "keep_best": {"type": "boolean"},
          "retire": {"type": "string", "enum": ["success", "failure"]}},
         ["case", "observed", "proposal"]),
    spec("write_skill", "Save plan(state,args) JavaScript and a concise invocation example. "
         "cases lists episode-N identifiers, [] for a general skill. Use one behavior per file.",
         {"path": TEXT, "content": TEXT, "purpose": TEXT, "when": TEXT, "example_json": TEXT,
          "cases": {"type": "array", "items": TEXT}},
         ["path", "content", "purpose", "when", "example_json", "cases"]),
    spec("retire_skill", "Disable a skill when its assumptions fail. Preserve its evidence.",
         {"path": TEXT, "reason": TEXT}, ["path", "reason"]),
    spec("list_skills", "Read skill conditions, scope, examples and episode-level use counts.", {}),
]


def short(value, limit, *, optional=False):
    if not isinstance(value, str) or len(value) > limit or (not optional and not value.strip()):
        raise ValueError(f"Provide concise text of at most {limit} characters")
    return " ".join(value.split())


def catalog(work):
    path = work / CATALOG
    return read(path) if path.is_file() else {}


def memory(work, name, args):
    if name == "list_memory":
        return [f for f in files(work) if f != CATALOG], []
    if name == "write_memory":
        if not isinstance(args["path"], str) or not args["path"].startswith("notes/"):
            raise ValueError("Use record_case or write_skill in the Improver. Workers may write private notes.")
        if args["path"] == "notes/shared.md" and len(args["content"]) > SHARED_LIMIT:
            raise ValueError(f"Keep shared.md within {SHARED_LIMIT} characters. Move details to other notes.")
    return memory_call(work, name, args)


def record_case(work, number, review, args, original):
    case = review.brief["case"]
    if not re.fullmatch(r"episode-\d+", case):
        raise ValueError("Invalid episode")
    path = f"cases/{case}.md"
    previous = (work / path).read_text() if (work / path).exists() else ""
    original.setdefault(case, previous)
    slots = {line.split(" ", 1)[0]: line for line in previous.splitlines()}
    observed = short(args["observed"], 420, optional=True)
    proposal = short(args["proposal"], 420, optional=True)
    if args.get("retire") in ("success", "failure"):
        slots.pop(args["retire"], None)
    outcome = "success" if review.brief["success"] else "failure"
    if observed and not (outcome == "success" and args.get("keep_best") and outcome in slots):
        slots[outcome] = f"{outcome} [Observed R{number}] {observed}"
    slots["next"] = f"next [Proposed R{number}] {proposal}" if proposal else ""
    card = "\n".join(slots[k] for k in ("success", "failure", "next") if slots.get(k))
    if not card:
        card = f"archived [Deprecated R{number}] No active advice."
    archive = work / f"cases/{case}_r{number-1}.md"
    if original[case] and original[case] != card and not archive.exists():
        archive.write_text(original[case])
    return memory_call(work, "write_memory", dict(path=path, content=card))


def status(entry, case=None):
    if entry.get("retired"):
        return "Deprecated"
    counts = [entry["uses"].get(case, {})] if case else entry["uses"].values()
    if any(sum(history.values()) >= 2 for history in counts):
        return "Supported"
    return "Observed" if any(counts) else "Proposed"


def hints(registry, case):
    relevant = [(path, item) for path, item in registry.items()
                if not item.get("retired") and (not item["cases"] or case in item["cases"])]
    relevant.sort(key=lambda pair: (not pair[1]["cases"], status(pair[1], case) != "Supported", pair[0]))
    return {path: f'[{status(item, case)}] {item["purpose"]}. When {item["when"]}. '
                  f'run_skill({json.dumps(dict(path=path, arguments_json=item["example_json"]), ensure_ascii=False)})'
            for path, item in relevant[:3]}


class Editor:
    def __init__(self, work, number, reviews):
        self.work, self.number, self.reviews = work, number, reviews
        self.original_cards = {}
        self.registry = catalog(work)
        for case, review in reviews.items():
            for name, data in review.documents.items():
                if not name.endswith("/memory_usage.json"):
                    continue
                for call in json.loads(data)["skills"]:
                    item = self.registry.get(call["path"])
                    if (item and call["revision"] == item["revision"] and call["result"] == "executed"
                            and not item.get("retired") and (not item["cases"] or case in item["cases"])):
                        # Multiple uses in one episode count once, even across interventions.
                        item["uses"].setdefault(case, {})[str(number)] = review.brief["success"]
        if number == 1:
            self.write_skill(dict(path="skills/review.js", content=DEFAULT_REVIEW, cases=[],
                                  purpose="Review the current view, checkpoint estimates and recent views",
                                  when="starting a correction, before moving", example_json="{}"))
        elif self.registry:
            save(work / CATALOG, self.registry)

    def write_skill(self, args):
        path = args["path"]
        if not re.fullmatch(r"skills/[A-Za-z0-9_-]{1,64}\.js", path):
            raise ValueError("Expected skills/NAME.js")
        if not isinstance(args["cases"], list) or not set(args["cases"]).issubset(self.reviews):
            raise ValueError("Use case IDs from this cohort")
        example = json.loads(args["example_json"])
        if not isinstance(example, dict):
            raise ValueError("Example must be a JSON object")
        item = dict(purpose=short(args["purpose"], 110), when=short(args["when"], 160),
                    example_json=json.dumps(example, ensure_ascii=False, separators=(",", ":")),
                    cases=sorted(set(args["cases"])), revision=self.number, uses={})
        if len(item["example_json"]) > 180:
            raise ValueError("Keep the argument example within 180 characters")
        old = self.registry.get(path)
        if old and (self.work / path).read_text() == args["content"]:
            item.update(revision=old["revision"], uses=old["uses"])
        result = memory_call(self.work, "write_memory", dict(path=path, content=args["content"]))
        self.registry[path] = item
        save(self.work / CATALOG, self.registry)
        return result

    def dispatch(self, name, args):
        if name == "record_case":
            return record_case(self.work, self.number, self.reviews[args["case"]], args, self.original_cards)
        if name == "write_skill":
            return self.write_skill(args)
        if name == "retire_skill":
            self.registry[args["path"]]["retired"] = short(args["reason"], 180)
            save(self.work / CATALOG, self.registry)
            return {"state": "Deprecated"}, []
        if name == "list_skills":
            return {p: dict(item, state=status(item)) for p, item in self.registry.items()}, []
        return memory(self.work, name, args)
