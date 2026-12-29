"""Run an isolated Codex CLI thread with experiment-owned multimodal tools."""
import base64
import io
import json
import os
from pathlib import Path
import queue
import signal
import subprocess
import tempfile
import threading
import time
from datetime import datetime, timezone


from prepare import BASE, save

BINARY = BASE / "codex-recovery/bin/codex-recovery"
MODEL = "gpt-6.2-sol"
EFFORT = "high"


def now():
    return datetime.now(timezone.utc).isoformat()


def log(path, entry):
    with path.open("a") as stream:
        stream.write(json.dumps(dict(at=now(), **entry), ensure_ascii=False) + "\n")


def spec(name, description, properties=None, required=()):
    return dict(type="function", name=name, description=description, deferLoading=False,
                inputSchema=dict(type="object", properties=properties or {}, required=list(required),
                                 additionalProperties=False))


def model_image(path):
    from PIL import Image
    buf = io.BytesIO()
    with Image.open(path) as im:
        im.convert("RGB").save(buf, format="JPEG", quality=90)
    return {"type": "inputImage", "imageUrl": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()}


def run_codex(folder, prompt, specs, dispatch, done, *, model=MODEL, effort=EFFORT, service_tier=None, launcher=BINARY,
              first_tool_timeout_s=300, next_tool_timeout_s=600):
    """Handle tool calls sequentially on the simulator thread, including their image replies."""
    if Path(launcher).resolve()!=BINARY.resolve() or (model,effort)!=(MODEL,EFFORT):
        raise RuntimeError("Expected the isolated high-effort Recovery launcher")
    from quota import read_counter
    read_counter()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "prompt.txt").write_text(prompt)
    events = folder / "context.jsonl"
    command = [str(launcher), "app-server", "--stdio", "-c", f"model_reasoning_effort={json.dumps(effort)}",
               "-c", 'web_search="disabled"', "-c", "project_doc_max_bytes=0"]
    tier_args = {}
    if service_tier:
        command += ["-c", "service_tier=" + json.dumps(service_tier)]
        tier_args["serviceTier"] = service_tier
    for feature in ("apps", "plugins", "hooks", "shell_tool", "unified_exec", "shell_snapshot",
                    "view_image", "image_generation", "multi_agent", "memories"):
        command += ["--disable", feature]
    with tempfile.TemporaryDirectory(prefix="rxr-codex-", dir="/tmp") as empty, (folder / "codex.log").open("ab") as errors:
        proc = subprocess.Popen(command, cwd=empty, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=errors, start_new_session=True)
        inbox = queue.Queue()

        def receive():
            try:
                for line in proc.stdout:
                    inbox.put(json.loads(line))
            except (ValueError, OSError) as exc:
                inbox.put({"read_error": str(exc)})
            finally:
                inbox.put(None)

        reader = threading.Thread(target=receive, daemon=True)
        reader.start()

        def send(message):
            proc.stdin.write(json.dumps(message).encode() + b"\n")
            proc.stdin.flush()

        thread = None
        try:
            send(dict(id=1, method="initialize", params=dict(
                clientInfo=dict(name="rxr_handoff", version="1.0"),
                capabilities=dict(experimentalApi=True))))
            deadline = time.monotonic() + first_tool_timeout_s
            count = 0
            while True:
                try:
                    msg = inbox.get(timeout=max(0.1, deadline - time.monotonic()))
                except queue.Empty:
                    raise TimeoutError("No Codex progress before timeout")
                if msg is None or "read_error" in msg:
                    raise RuntimeError(f"Codex connection closed: {folder}")
                method = msg.get("method")
                if method is None and "error" in msg:
                    raise RuntimeError("Codex RPC error: " + str(msg["error"])[:1200])
                if method is None:
                    if msg["id"] == 1:
                        send(dict(method="initialized"))
                        send(dict(id=2, method="thread/start", params=dict(
                            model=model, **tier_args, allowProviderModelFallback=False, ephemeral=True, cwd=empty,
                            approvalPolicy="never", sandbox="read-only", dynamicTools=specs,
                            baseInstructions="You are a navigation research agent. Use only the tools supplied for the experiment. Follow the task and report the result briefly.",
                            config={"model_reasoning_effort": effort, "mcp_servers": {}})))
                    elif msg["id"] == 2:
                        r = msg["result"]
                        if (r["model"], r["reasoningEffort"]) != (model, effort):
                            raise RuntimeError(f"Unexpected Codex model/effort: {r['model']}/{r['reasoningEffort']}")
                        if service_tier and r.get("serviceTier") != service_tier:
                            raise RuntimeError(f"Requested {service_tier} unavailable for {model}")
                        thread = r["thread"]["id"]
                        save(folder / "session.json", dict(thread=thread, model=r["model"], effort=r["reasoningEffort"],
                             launcher=str(launcher), service_tier=r.get("serviceTier"), provider_id="navigation_relay", isolated_home=True, started=now(),
                             first_tool_timeout_s=first_tool_timeout_s, next_tool_timeout_s=next_tool_timeout_s))
                        send(dict(id=3, method="turn/start", params=dict(
                            threadId=thread, model=model, effort=effort, **tier_args,
                            input=[dict(type="text", text=prompt, text_elements=[])])))
                    continue

                p = msg.get("params", {})
                if method == "item/tool/call":
                    if p["threadId"] != thread:
                        raise RuntimeError("Unexpected tool-call thread")
                    name, args = p["tool"], p["arguments"]
                    call = dict(tool=name, arguments=args, call_id=p["callId"])
                    try:
                        result, images = dispatch(name, args)
                        data = [dict(type="inputText", text=json.dumps(result, ensure_ascii=False))]
                        for label, path in images:
                            data.extend([dict(type="inputText", text=str(label)), model_image(path)])
                        log(events, dict(call, result=result, images=[str(k) for k, _ in images]))
                        reply = dict(contentItems=data, success=True)
                    except (ValueError, KeyError, TypeError, FileNotFoundError) as exc:
                        log(events, dict(call, error=str(exc)))
                        reply = dict(contentItems=[dict(type="inputText", text=str(exc))], success=False)
                    send(dict(id=msg["id"], result=reply))
                    count += 1
                    deadline = time.monotonic() + next_tool_timeout_s
                elif "id" in msg:
                    send(dict(id=msg["id"], error={"code": -32601, "message": "Not available in this experiment"}))
                elif method == "model/rerouted":
                    raise RuntimeError("Codex rerouted the requested model")
                elif method == "item/completed":
                    item = p.get("item", {})
                    if item.get("type") == "agentMessage":
                        log(events, {"assistant": item.get("text", "")})
                elif method == "turn/completed":
                    turn = p["turn"]
                    if turn["status"] != "completed":
                        raise RuntimeError(f"Codex turn {turn['status']}: {str(turn.get('error'))[:1000]}")
                    if not done():
                        raise RuntimeError("Agent ended without completing its navigation/update tool")
                    return count
        finally:
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
                except ProcessLookupError:
                    pass
            proc.stdin.close()
            proc.stdout.close()
            reader.join(timeout=1)
