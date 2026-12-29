"""Responses transport for the standalone robot loop, with prior tool images replayed in order."""
import time
from urllib.parse import urlsplit

import requests


class ResponsesTools:
    def __init__(self, endpoint, *, service_tier=None, timeout=600, rsi=False):
        parsed = urlsplit(endpoint)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("The Responses endpoint must be an HTTPS URL.")
        self.endpoint = endpoint
        self.service_tier = service_tier
        self.timeout = timeout
        self.rsi = rsi
        self.history = []
        self.cursor = 0

    def __call__(self, session, key, model, messages, effort, tools):
        for msg in messages[self.cursor:]:
            if msg["role"] == "user":
                self.history.append({"role": "user", "content": [{"type": "input_text", "text": msg["content"]}]})
            elif msg["role"] == "tool":
                parts = []
                for part in msg["content"]:
                    if part["type"] == "text":
                        parts.append({"type": "input_text", "text": part["text"]})
                    elif part["type"] == "image_url":
                        parts.append({"type": "input_image", "image_url": part["image_url"]["url"]})
                    else:
                        raise ValueError("Unsupported tool result part")
                self.history.append({"type": "function_call_output", "call_id": msg["tool_call_id"], "output": parts})
        self.cursor = len(messages)
        body = dict(model=model, instructions=messages[0]["content"], input=self.history,
                    tools=[dict(type="function", **t["function"]) for t in tools], tool_choice="required",
                    store=False, include=["reasoning.encrypted_content"])
        if self.service_tier:
            body["service_tier"] = self.service_tier
        if self.rsi:
            body["tool_choice"] = "auto"
            body["parallel_tool_calls"] = False
        if effort:
            body["reasoning"] = {"effort": effort}
        for attempt in range(3):
            delay = 2 ** attempt
            try:
                resp = session.post(self.endpoint, json=body, headers={"Authorization": "Bearer " + key},
                                    allow_redirects=False, timeout=(60, self.timeout))
            except (requests.Timeout, requests.ConnectionError):
                if attempt == 2:
                    raise
            else:
                if resp.status_code == 200:
                    break
                if resp.status_code not in (429, 500, 502, 503, 504) or attempt == 2:
                    raise RuntimeError(f"Responses HTTP {resp.status_code}: {resp.text.replace(key, '[redacted]')[:400]}")
                retry_after = resp.headers.get("Retry-After", "")
                if retry_after.isdigit():
                    delay = max(delay, int(retry_after))
            time.sleep(delay)
        result = resp.json()
        if result.get("model") != model or result.get("status") != "completed":
            raise RuntimeError(f"Unexpected Responses model or status: {result.get('model')}, {result.get('status')}")
        if self.service_tier and result.get("service_tier") not in (None, self.service_tier):
            raise RuntimeError("Unexpected Responses service tier")
        confirmed_effort = (result.get("reasoning") or {}).get("effort")
        if confirmed_effort is not None and effort and confirmed_effort != effort:
            raise RuntimeError(f"Responses returned reasoning effort {confirmed_effort!r}, expected {effort!r}")
        # Preserve native output including opaque reasoning items; the shared loop supplies tool results next.
        self.history.extend(result["output"])
        self.last_output = result["output"]
        calls = [{"id": item["call_id"], "type": "function",
                  "function": {"name": item["name"], "arguments": item["arguments"]}}
                 for item in result["output"] if item["type"] == "function_call"]
        return {"choices": [{"finish_reason": "tool_calls" if calls else "stop",
                             "message": {"content": None, "tool_calls": calls}}],
                "usage": result.get("usage"), "model": result["model"], "effort": confirmed_effort}
