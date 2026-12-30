"""Run the recovery and RSI dynamic-tool contracts directly over a multimodal tool transport."""
import json
import os
import uuid
from datetime import datetime, timezone

import requests

from core.recovery_harness import image_part
from core.recovery_responses import ResponsesTools


INSTRUCTIONS = ("You are a navigation research agent. Use only the tools supplied for the experiment. "
                "Follow the task and report the result briefly.")


def now():
    return datetime.now(timezone.utc).isoformat()


def run_responses(folder, prompt, specs, dispatch, done, *, endpoint, model, effort,
                  service_tier=None, launcher=None, first_tool_timeout_s=300, next_tool_timeout_s=600,
                  finish_on_done=False, https_proxy=None):
    """Run one fresh tool session. T2 ends at handoff; RSI still reads the final answer."""
    key = os.environ.get("RECOVERY_API_KEY")
    if not key:
        raise ValueError("Set RECOVERY_API_KEY for the Responses harness")
    transport = ResponsesTools(endpoint, service_tier=service_tier, timeout=first_tool_timeout_s, rsi=True)
    return run_tools(folder, prompt, specs, dispatch, done, key=key, model=model, effort=effort,
                     transport=transport, backend="responses", service_tier=service_tier,
                     first_tool_timeout_s=first_tool_timeout_s, next_tool_timeout_s=next_tool_timeout_s,
                     finish_on_done=finish_on_done, https_proxy=https_proxy)


def run_tools(folder, prompt, specs, dispatch, done, *, key, model, effort, transport, backend,
              service_tier, first_tool_timeout_s, next_tool_timeout_s, finish_on_done, https_proxy=None,
              instructions=INSTRUCTIONS, initial_images=(), max_calls=None):
    tools = [{"type": "function", "function": dict(name=s["name"], description=s["description"],
              parameters=s["inputSchema"], strict=False)} for s in specs]
    allowed = {s["name"] for s in specs}
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "prompt.txt").write_text(prompt)
    metadata = dict(thread=str(uuid.uuid4()), model=model, effort=effort, launcher=backend,
                    service_tier=service_tier, started=now(), first_tool_timeout_s=first_tool_timeout_s,
                    next_tool_timeout_s=next_tool_timeout_s)
    (folder / "session.json").write_text(json.dumps(metadata, indent=2) + "\n")
    user_input = prompt
    if initial_images:
        user_input = [dict(type="text", text=prompt)]
        for label, path in initial_images:
            user_input.extend([dict(type="text", text=str(label)), image_part(path)])
    messages = [dict(role="system", content=instructions), dict(role="user", content=user_input)]
    seen = set()
    with requests.Session() as session, (folder / "context.jsonl").open("a") as stream:
        session.trust_env = False
        if https_proxy:
            session.proxies["https"] = https_proxy

        def log(**fields):
            print(json.dumps(dict(at=now(), **fields), ensure_ascii=False), file=stream, flush=True)

        while True:
            if max_calls is not None and len(seen) >= max_calls:
                raise RuntimeError("Tool budget reached without submission")
            reply = transport(session, key, model, messages, effort, tools)
            if reply.get("usage") is not None:
                with (folder / "usage.jsonl").open("a") as usage:
                    print(json.dumps(dict(at=now(), model=reply["model"], effort=reply["effort"],
                                          usage=reply["usage"])), file=usage)
            for item in transport.last_output:
                if item["type"] == "message":
                    log(assistant="".join(p.get("text", "") for p in item["content"]))
            calls = reply["choices"][0]["message"]["tool_calls"]
            if not calls:
                if not done():
                    raise RuntimeError("Agent ended without completing its navigation/update tool")
                return len(seen)
            if done():
                raise RuntimeError("Agent requested more tools after completing the task")
            for call in calls:
                cid, fn = call["id"], call["function"]
                if not cid or cid in seen:
                    raise RuntimeError("Missing or repeated tool call id")
                seen.add(cid)
                name, args = fn["name"], fn["arguments"]
                try:
                    args = json.loads(args)
                    if not isinstance(args, dict) or name not in allowed:
                        raise ValueError("Expected a registered tool and object arguments")
                    if done():
                        raise ValueError("Control already ended")
                    result, images = dispatch(name, args)
                    content = [dict(type="text", text=json.dumps(result, ensure_ascii=False))]
                    for label, path in images:
                        content.extend([dict(type="text", text=str(label)), image_part(path)])
                    log(tool=name, arguments=args, call_id=cid, result=result, images=[str(k) for k, _ in images])
                except (ValueError, KeyError, TypeError, FileNotFoundError) as exc:
                    log(tool=name, arguments=args, call_id=cid, error=str(exc))
                    content = [dict(type="text", text=str(exc))]
                # No further request (or subsequent batched action) after a committed handoff.
                if finish_on_done and done():
                    return len(seen)
                messages.append(dict(role="tool", tool_call_id=cid, content=content))
                transport.timeout = next_tool_timeout_s
