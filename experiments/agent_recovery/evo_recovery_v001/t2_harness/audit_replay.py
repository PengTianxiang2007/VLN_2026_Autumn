"""Compare both T2 adapters offline against recorded tool traces. No model or simulator."""
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import run as t2


ARCHIVE = t2.ROOT / "outputs" / t2.T2.relative_to(t2.ROOT / "experiments")


def replay(number, alarm):
    directory = ARCHIVE / f"episodes/episode-{number}"
    logged = directory / f"alarm-{alarm:02}/try-0"
    prompt = (logged/"prompt.txt").read_text()
    assert prompt == t2.CONTRACT["prompt"]
    trace = [v for v in map(json.loads, (logged/"context.jsonl").read_text().splitlines()) if "tool" in v]
    assert trace[-1]["tool"] == "handoff"
    session = json.loads((logged/"session.json").read_text())
    model, effort = session["model"], session["effort"]
    # Feed the original calls to the CLI protocol adapter. Capture its actual outgoing messages.
    inbox = [{"id": 1}, {"id": 2, "result": {"model": model, "reasoningEffort": effort,
                                            "thread": {"id": "offline"}}}, {"id": 3}]
    for j, row in enumerate(trace):
        inbox.append(dict(id=j+4, method="item/tool/call", params=dict(threadId="offline",
                          callId=row["call_id"], tool=row["tool"], arguments=row["arguments"])))
    inbox.append(dict(method="turn/completed", params={"turn": {"status": "completed"}}))
    proc = Mock()
    proc.poll.return_value = 0
    proc.stdout = io.BytesIO(b"".join(json.dumps(x).encode()+b"\n" for x in inbox))
    sent = []
    proc.stdin.write.side_effect = lambda b: sent.append(json.loads(b))
    sizes = []
    replies = []
    images = 0

    def post(url, **kw):
        nonlocal images
        assert url == "https://example.invalid/v1/responses"
        body = kw["json"]
        json.dumps(body, allow_nan=False)
        sizes.append(len(json.dumps(body)))
        assert body["instructions"] == sent[2]["params"]["baseInstructions"]
        assert body["input"][0]["content"][0]["text"] == sent[3]["params"]["input"][0]["text"]
        assert body["model"] == model and body["reasoning"]["effort"] == effort
        assert [(s["name"], s["description"], s["parameters"]) for s in body["tools"]] == [
            (s["name"], s["description"], s["inputSchema"]) for s in sent[2]["params"]["dynamicTools"]]
        n = len(sizes)-1
        assert len(body["input"]) == 1+2*n
        for j in range(n):
            prev, out = body["input"][1+2*j:3+2*j]
            assert prev["call_id"] == out["call_id"] == trace[j]["call_id"]
            assert out["type"] == "function_call_output"
            native = replies[j]["contentItems"]
            actual = out["output"]
            assert len(actual) == len(native)
            for a, b in zip(actual, native):
                if b["type"] == "inputImage":
                    assert a == {"type": "input_image", "image_url": b["imageUrl"]}
                    images += int(j == n-1)
                else:
                    assert a == {"type": "input_text", "text": b["text"]}
        row = trace[n]
        item = dict(type="function_call", call_id=row["call_id"], name=row["tool"],
                    arguments=json.dumps(row["arguments"]))
        resp = Mock(status_code=200)
        resp.json.return_value = dict(model=model, status="completed", output=[item], reasoning=dict(effort=effort))
        return resp

    with TemporaryDirectory() as tmp, patch.dict(os.environ, RECOVERY_API_KEY="offline",
                                                RECOVERY_RESPONSES_ENDPOINT="https://example.invalid/v1/responses"):
        for backend in ("codex", "responses"):
            v = t2.configure(backend, model, effort)
            issued = []

            def dispatch(name, args):
                row = trace[len(issued)]
                assert (name, args) == (row["tool"], row["arguments"])
                issued.append(name)
                return row["result"], [(label, directory / "rgb" / f"{int(label.split()[1]):04}.png")
                                       for label in row["images"]]

            path = Path(tmp)/backend
            with patch("subprocess.Popen", return_value=proc) as popen, patch("requests.Session.post", side_effect=post):
                count = v.base.run_codex(path, v.base.PROMPT, v.base.TOOLS, dispatch,
                                         lambda: issued[-1:] == ["handoff"], model=v.MODEL, effort=v.EFFORT)
                assert popen.call_count == int(backend == "codex")
                assert count == len(trace)
            if backend == "codex":
                replies = [m["result"] for m in sent if "result" in m]
                assert len(replies) == len(trace)
            events = list(map(json.loads, (path/"context.jsonl").read_text().splitlines()))
            assert len(events) == len(trace)
            for actual, old in zip(events, trace):
                for k in ("tool", "arguments", "call_id", "result", "images"):
                    assert actual[k] == old[k]
    assert images == sum(len(row["images"]) for row in trace)
    print(number, alarm, "calls", len(trace), "image occurrences", images, "max bytes", max(sizes),
          "total bytes", sum(sizes), "move steps", sum(len(x["arguments"]["actions"]) for x in trace if x["tool"]=="move"))


if __name__ == "__main__":
    for case in [(330, 3), (308, 1), (308, 2)]:
        replay(*case)
