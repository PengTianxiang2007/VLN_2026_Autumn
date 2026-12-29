"""A single-episode, multimodal tool loop for the navigation recovery agent."""
import base64
import io
import json
import time

import requests
from PIL import Image


ACTIONS = ("forward", "turn_left", "turn_right", "finish_return")
SYSTEM = (
    "You control a robot through four tools. Call one or more tools per turn. "
    "Calls execute in the order you emit them. step repeats one native action count times. "
    "Its show argument selects the 1-based steps whose images you want back: e.g. "
    "turn_left count 3 show [] then forward count 5 show [5] only returns the final view. "
    "Omit show to see the last view of that call. Every movement frame remains available by ID. "
    "Only finish_return sends STOP. Use the images and the original instruction to decide."
)


def tool(name, description, properties=None, required=()):
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties or {},
                       "required": list(required), "additionalProperties": False},
    }}


TOOLS = [
    tool("observe", "Return current front RGB, frame ID and remaining budget without moving."),
    tool("read_checkpoints", "Read the complete checkpoint JSON available when the alarm arrived."),
    tool("get_past_frame", "Read a previously experienced front RGB by frame ID without moving.",
         {"frame_id": {"type": "integer", "minimum": 0}}, ["frame_id"]),
    tool("step", "Execute native movement(s) or declare arrival. Selected images follow the status.",
         {"action": {"type": "string", "enum": list(ACTIONS)},
          "count": {"type": "integer", "minimum": 1, "description": "Defaults to 1. STOP takes count 1."},
          "show": {"type": "array", "items": {"type": "integer", "minimum": 1},
                   "description": "1-based steps within this call. Default: last. []: no images."}},
         ["action"]),
]


def dispatch(robot, name, args):
    """Return public status and ordered (frame ID, image path) pairs."""
    if not isinstance(args, dict):
        raise ValueError("Tool arguments must be an object.")
    if name in ("observe", "read_checkpoints") and not args:
        if name == "read_checkpoints":
            return robot.checkpoints, []
        return robot.status(), [(robot.frame, robot.image(robot.frame))]
    if name == "get_past_frame" and set(args) == {"frame_id"}:
        frame = args["frame_id"]
        if type(frame) is not int or not 0 <= frame <= robot.frame:
            raise ValueError("Requested frame is outside the observed trajectory.")
        return {"frame_id": frame}, [(frame, robot.image(frame))]
    if name != "step" or set(args) - {"action", "count", "show"}:
        raise ValueError("Unknown tool or unexpected arguments.")
    action, count = args.get("action"), args.get("count", 1)
    if action not in ACTIONS or type(count) is not int or count < 1:
        raise ValueError("Specify a native action and a positive integer count.")
    if action == "finish_return" and count != 1:
        raise ValueError("STOP takes exactly one call.")
    if action != "finish_return" and count > robot.remaining:
        raise ValueError(f"Only {robot.remaining} movements remain. Reduce count.")
    show = args.get("show", [count])
    if not isinstance(show, list) or any(type(i) is not int or not 1 <= i <= count for i in show):
        raise ValueError("show must list 1-based indices within count.")
    images = []
    for i in range(1, count + 1):
        robot.step(action)
        if i in show:
            images.append((robot.frame, robot.image(robot.frame)))
        if robot.finished:
            break
    return robot.status(), images


def append_event(folder, event):
    with (folder / "context.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event, ensure_ascii=False) + "\n")


def image_part(path):
    buf = io.BytesIO()
    with Image.open(path) as img:
        img.convert("RGB").save(buf, format="JPEG", quality=90)
    data = base64.b64encode(buf.getvalue()).decode("ascii")
    return {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + data}}


def complete(session, key, model, messages, effort=None, *, tools=None, timeout=None):
    # Retry only inference. Robot actions run after a response has been accepted.
    body = dict(model=model, messages=messages, tools=TOOLS if tools is None else tools, tool_choice="required",
                thinking={"type": "disabled"}, max_tokens=2048)
    if effort:
        body.update(thinking={"type": "enabled"}, reasoning_effort=effort, max_tokens=32768)
    for attempt in range(3):
        try:
            res = session.post("https://api.deepseek.com/chat/completions", json=body,
                               headers={"Authorization": "Bearer " + key}, timeout=(15, timeout or (600 if effort else 150)),
                               allow_redirects=False)
        except (requests.Timeout, requests.ConnectionError):
            if attempt == 2:
                raise
        else:
            if res.status_code == 200:
                return res.json()
            if res.status_code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise RuntimeError(f"DeepSeek HTTP {res.status_code}: {res.text.replace(key, '[redacted]')[:400]}")
        delay = 2 ** attempt
        if 'res' in locals() and res.status_code == 429:
            retry_after = res.headers.get("Retry-After", "")
            if retry_after.isdigit():
                delay = max(delay, int(retry_after))
        time.sleep(delay)


def recover(robot, prompt, folder, key, model="deepseek-flash", effort=None, transport=None, *, handback=False):
    tools = TOOLS
    system = SYSTEM
    if handback:
        if transport is None:
            raise ValueError("Handback requires a Responses transport")
        tools = TOOLS + [tool("handoff", "Return control at the current pose with the remaining instruction.",
                              {"instruction": {"type": "string", "minLength": 1}}, ["instruction"])]
        system = SYSTEM.replace("four tools", "the available tools") + (
            " Use handoff as soon as the robot is on the correct instructed path."
            " Only send STOP if the final destination and stopping condition have already been reached.")
    messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
    append_event(folder, {"initial": messages, "model": model, "effort": effort, "tools": tools})
    turn = idle = 0
    reminded = False
    with requests.Session() as session:
        session.trust_env = False
        while not robot.finished:
            turn += 1
            at_budget = robot.remaining == 0
            start = robot.frame
            started = time.monotonic()
            reply = (transport(session, key, model, messages, effort, tools) if transport
                     else complete(session, key, model, messages, effort))
            choice = reply["choices"][0]
            msg = choice["message"]
            calls = msg.get("tool_calls") or []
            reason = choice["finish_reason"]
            assistant = dict(role="assistant", content=msg.get("content"))
            if calls:
                assistant["tool_calls"] = calls
            append_event(folder, {"turn": turn, "assistant": assistant, "finish_reason": reason,
                                  "frame_id": robot.frame, "remaining": robot.remaining,
                                  "usage": reply.get("usage"), "api_seconds": time.monotonic()-started,
                                  "response_model": reply.get("model"), "response_effort": reply.get("effort")})
            # DeepSeek requires the preceding reasoning field back during a thinking-mode tool loop.
            wire_message = dict(assistant)
            if effort and "reasoning_content" in msg:
                wire_message["reasoning_content"] = msg["reasoning_content"]
            messages.append(wire_message)
            if not calls and reason == "stop":
                if at_budget:
                    break  # The prompt allows an unfinished-route report. No native STOP was sent.
                if not reminded:
                    reminder = (f"{robot.remaining} movements remain. Call a robot tool to continue. "
                                "If you have arrived, call step with action finish_return.")
                    messages.append({"role": "user", "content": reminder})
                    append_event(folder, {"turn": turn, "reminder": reminder})
                    reminded = True
                    continue
            if not calls or reason == "length":
                raise RuntimeError(f"Incomplete {model} tool decision on turn {turn}: {reason}")
            reminded = False
            for call in calls:
                fn = call["function"]
                try:
                    args = json.loads(fn["arguments"])
                    if robot.finished:
                        raise ValueError("Episode already ended.")
                    if handback and fn["name"] == "handoff":
                        if not isinstance(args, dict) or set(args) != {"instruction"} or not isinstance(args["instruction"], str) or not args["instruction"].strip():
                            raise ValueError("Provide a nonempty remaining navigation instruction.")
                        robot.next_instruction = args["instruction"].strip()
                        result, images = {"control": "StreamVLN", "frame_id": robot.frame}, []
                    else:
                        result, images = dispatch(robot, fn["name"], args)
                except ValueError as err:
                    result, images = {"error": str(err)}, []
                content = [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]
                for frame, path in images:
                    content.extend([{"type": "text", "text": f"frame_id={frame}"}, image_part(path)])
                messages.append({"role": "tool", "tool_call_id": call["id"], "content": content})
                append_event(folder, {"turn": turn, "tool_call_id": call["id"], "tool": fn["name"],
                                      "result": result, "images": [f for f, _ in images]})
                if handback and getattr(robot, "next_instruction", None):
                    return turn  # Discard any queued calls from the old controller.
            print(f"turn {turn} | frame {robot.frame} | {robot.remaining} movements left", flush=True)
            if at_budget:
                break  # One final decision can declare arrival using the free STOP.
            idle = idle + 1 if robot.frame == start else 0
            if idle >= 15 and not robot.finished:
                raise RuntimeError("15 consecutive model decisions without movement or STOP.")
    return turn
