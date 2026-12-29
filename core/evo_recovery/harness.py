"""Bind a frozen navigation tool dispatcher to Codex or a direct API loop."""
from functools import partial
import os
from urllib.parse import urlsplit

from core.rsi_harness import run_responses, run_tools
from core.recovery_harness import complete


def responses_endpoint():
    endpoint = os.environ.get("RECOVERY_RESPONSES_ENDPOINT", "").strip()
    url = urlsplit(endpoint)
    if (url.scheme != "https" or not url.hostname or url.username is not None
            or url.password is not None or url.query or url.fragment):
        raise ValueError("Set RECOVERY_RESPONSES_ENDPOINT to the full HTTPS Responses URL without credentials")
    return endpoint


def select_runner(backend, codex_runner, *, api_key=None):
    """Keep the original positional arguments, including simulator-thread dispatch and done."""
    if backend == "codex":
        return codex_runner
    if backend == "deepseek":
        if not api_key:
            raise ValueError("Provide the DeepSeek key via --key-stdin or RECOVERY_API_KEY")
        return partial(run_deepseek, key=api_key)
    if backend != "responses":
        raise ValueError("Expected codex, responses or deepseek")
    if not os.environ.get("RECOVERY_API_KEY", "").strip():
        raise ValueError("Set RECOVERY_API_KEY for the Responses harness")
    return partial(run_responses, endpoint=responses_endpoint(), finish_on_done=True)


class DeepSeekTools:
    """Keep native Chat messages in memory; log only public text and tool actions."""

    def __init__(self, timeout):
        self.timeout = timeout

    def __call__(self, session, key, model, messages, effort, tools):
        # DeepSeek uses Chat tool messages with text and image_url parts.
        functions = [{"type": "function", "function": {
            k: v for k, v in t["function"].items() if k != "strict"}} for t in tools]
        reply = complete(session, key, model, messages, effort, tools=functions, timeout=self.timeout)
        if reply.get("model") != model:
            raise RuntimeError(f"Unexpected DeepSeek model: {reply.get('model')!r}")
        choice = reply["choices"][0]
        if choice.get("finish_reason") not in ("tool_calls", "stop"):
            raise RuntimeError(f"Incomplete DeepSeek turn: {choice.get('finish_reason')!r}")
        msg = choice["message"]
        assistant = dict(role="assistant", content=msg.get("content"))
        if msg.get("tool_calls"):
            assistant["tool_calls"] = msg["tool_calls"]
        if effort and "reasoning_content" in msg:
            assistant["reasoning_content"] = msg["reasoning_content"]
        messages.append(assistant)
        self.last_output = []
        if msg.get("content"):
            self.last_output.append(dict(type="message", content=[dict(text=msg["content"])]))
        reply.setdefault("effort", reply.get("reasoning_effort"))
        choice["message"].setdefault("tool_calls", [])
        return reply


def run_deepseek(folder, prompt, specs, dispatch, done, *, key, model, effort,
                 service_tier=None, launcher=None, first_tool_timeout_s=300, next_tool_timeout_s=600):
    if service_tier is not None:
        raise ValueError("DeepSeek uses the standard service tier")
    return run_tools(folder, prompt, specs, dispatch, done, key=key, model=model, effort=effort,
                     transport=DeepSeekTools(first_tool_timeout_s), backend="deepseek", service_tier=None,
                     first_tool_timeout_s=first_tool_timeout_s, next_tool_timeout_s=next_tool_timeout_s,
                     finish_on_done=True)
