"""Build the complete model-facing evidence before starting the Improver."""
from collections import Counter
from dataclasses import dataclass
import json
import re
from pathlib import Path

POLICY = "opennav100-success-only-v2"
ACTIONS = {None: "start", "MOVE_FORWARD": "forward", "TURN_LEFT": "turn_left",
           "TURN_RIGHT": "turn_right", "STOP": "stop", "forward": "forward",
           "turn_left": "turn_left", "turn_right": "turn_right", "finish_return": "stop"}


def count(value):
    if type(value) is not int or value < 0:
        raise ValueError("Expected a nonnegative integer")
    return value


def text(value):
    if not isinstance(value, str):
        raise ValueError("Expected text")
    return value


def memory_path(value, skill=False):
    pattern = r"skills/[A-Za-z0-9_-]+\.js"
    if not skill:
        pattern += r"|(?:notes|cases)/[A-Za-z0-9_-]+\.md"
    if not re.fullmatch(pattern, text(value)):
        raise ValueError("Invalid memory path")
    return value


def usage_view(path, start, end):
    """Expose only typed use events. Never pass replies, arguments, worker text or JS source."""
    raw = json.loads(path.read_bytes())
    result = {key: [memory_path(v) for v in raw[key]]
              for key in ("injected", "suggested", "reads", "writes")}
    result["skills"] = []
    for event in raw["skills"]:
        a, b = count(event["start"]), count(event["end"])
        if not start <= a <= b <= end or event["result"] not in ("failed", "partial", "observe_only", "executed"):
            raise ValueError("Invalid skill event")
        tools = [text(t) for t in event["tools"]]
        if event["result"] == "executed" and not set(tools) - {"observe"}:
            raise ValueError("No substantive skill operation")
        if not set(tools) <= {"step", "handoff", "get_past_frame", "observe", "read_checkpoints"}:
            raise ValueError("Unknown skill operation")
        result["skills"].append(dict(path=memory_path(event["path"], skill=True),
                                     revision=count(event["revision"]), result=event["result"],
                                     start=a, end=b, tools=tools))
    return result


def checkpoint_view(path):
    """Only the Qwen estimates already shown to the recovery worker."""
    raw = json.loads(path.read_bytes())
    alarm = {k: count(raw["alarm"][k]) for k in ("A", "B", "available_at")}
    checkpoints = []
    for item in raw["checkpoints"]:
        progress = item.get("estimated_completed_instruction")
        verdict = item.get("review_verdict")
        if verdict not in (None, "ON_ROUTE", "OFF_ROUTE"):
            raise ValueError("Unexpected review verdict")
        checkpoints.append(dict(frame=count(item["frame"]), available_at=count(item["available_at"]),
                                review_verdict=verdict,
                                estimated_completed_instruction=None if progress is None else text(progress)))
    return dict(alarm=alarm, checkpoints=checkpoints)


@dataclass
class Review:
    brief: dict
    documents: dict
    images: dict

    def query(self, name, args):
        # No file supplied by the caller is opened. Even offsets and lengths refer
        # to the reconstructed documents, never to the simulator logs.
        if name == "list_evidence":
            return sorted(self.documents), []
        if name == "read_evidence":
            data = self.documents.get(args["artifact"])
            if data is None:
                raise ValueError("Unknown review document")
            offset = count(args.get("offset", 0))
            return dict(content=data[offset:offset + 16000], length=len(data)), []
        if name == "see_frame":
            frame = count(args["frame"])
            if frame not in self.images:
                raise ValueError("Frame outside this trajectory")
            return dict(frame=frame), [(frame, self.images[frame])]
        raise ValueError("Unknown review tool")


def build_review(case, score, attempt):
    """Project a scored attempt onto observations and exactly one evaluation label."""
    success = score["success"]
    if success not in (0, 1):
        raise ValueError("Expected binary success")
    interventions, documents = [], {}
    for i, entry in enumerate(score["interventions"], 1):
        instruction = entry["next_instruction"]
        interventions.append(dict(start_global_frame=count(entry["start_global_frame"]),
                                  global_frame=count(entry["global_frame"]), moves=count(entry["moves"]),
                                  next_instruction=None if instruction is None else text(instruction)))
        name = f"intervention_{i:02d}/checkpoints.json"
        documents[name] = json.dumps(checkpoint_view(attempt / name), ensure_ascii=False)

        name = f"intervention_{i:02d}/memory_usage.json"
        if (attempt / name).is_file():
            usage = usage_view(attempt / name, entry["start_global_frame"], entry["global_frame"])
            documents[name] = json.dumps(usage, ensure_ascii=False)
            runs = Counter((s["path"], s["result"]) for s in usage["skills"])
            interventions[-1]["skill_runs"] = [dict(path=path, result=result, count=n)
                                                for (path, result), n in runs.items()]

    alarm = interventions[0]["start_global_frame"] if interventions else None
    brief = dict(case=text(case["case"]), instruction=text(case["instruction"]), success=int(success),
                 alarm=alarm, moves_total=count(score["moves"]), moves_by_agent=count(score["total_agent_moves"]),
                 interventions=interventions)

    # Derive image names from observed frame IDs. Ignore paths, sensors and pose
    # metadata in the logs. The launcher sends JPEG pixels and the frame ID only.
    capture = Path(json.loads((attempt / "first_leg.json").read_bytes())["capture"])
    if not capture.resolve().is_relative_to((attempt / "capture").resolve()):
        raise ValueError("Unexpected capture directory")
    images, trajectory = {}, []
    with (capture / "trace.jsonl").open() as stream:
        for line in stream:
            row = json.loads(line)
            frame = count(row["step"])
            images[frame] = capture / f"{frame:04d}.png"
            trajectory.append(dict(frame=frame, action=ACTIONS[row["action"]]))
    if alarm is not None:
        if alarm != max(images):
            raise ValueError("Alarm does not match end of observed prefix")
        images[alarm] = attempt / "frames" / f"{alarm:05d}.png"
        actions = attempt / "actions.jsonl"
        if actions.exists():
            with actions.open() as stream:
                for line in stream:
                    row = json.loads(line)
                    frame = count(row["frame_id"])
                    images[frame] = attempt / "frames" / f"{frame:05d}.png"
                    trajectory.append(dict(frame=frame, action=ACTIONS[row["action"]]))
    documents["trajectory.jsonl"] = "".join(json.dumps(t) + "\n" for t in trajectory)
    return Review(brief, documents, images)
