"""Apply the English checkpoint-only prompt once per six-frame block of C04."""
import base64
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter
from urllib.request import ProxyHandler, Request, build_opener

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")


def main():
    prior = json.loads((OUT.with_name("run_20261130_c04_3to8_01") / "plan.json").read_text())
    capture = Path(prior["capture"])
    episode = json.loads((capture / "episode.json").read_text())
    trace = [json.loads(s) for s in (capture / "trace.jsonl").read_text().splitlines()]
    assert str(episode["episode_id"]) == "6858" and trace[-1]["terminal"]
    assert [r["step"] for r in trace] == list(range(len(trace)))
    prompt_path = HERE / "prompt_en.txt"
    prompt = prompt_path.read_text()
    windows = [trace[i:i+6] for i in range(0,len(trace),6)]
    OUT.mkdir(parents=True, exist_ok=False)
    plan = dict(episode_id="6858", case="C04", model=prior["model"], endpoint=prior["endpoint"],
                capture=str(capture), seed=2, started=datetime.now(timezone.utc).isoformat(),
                frames=[[r["step"] for r in window] for window in windows],
                source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),prompt_path)})
    (OUT / "plan.json").write_text(json.dumps(plan, indent=2))
    opener = build_opener(ProxyHandler({}))
    with (OUT / "calls.jsonl").open("x") as log:
        for window in windows:
            start = perf_counter()
            content = []
            for index, frame in enumerate(window, 1):
                encoded = base64.b64encode((capture / frame["rgb"]).read_bytes()).decode("ascii")
                content.extend([dict(type="text",text=f"Photo {index}"),
                                dict(type="image_url", image_url=dict(url="data:image/png;base64," + encoded))])
            allowed = [str(i) for i in range(1,len(window)+1)] + ["NONE"]
            body = dict(model=prior["model"], temperature=0, seed=2, max_tokens=6,
                        chat_template_kwargs={"enable_thinking":False}, structured_outputs={"choice":allowed},
                        messages=[dict(role="system", content=prompt),dict(role="user",content=content)])
            request = Request(prior["endpoint"], data=json.dumps(body).encode(), headers={"Content-Type":"application/json"})
            sent = perf_counter()
            with opener.open(request, timeout=120) as response:
                raw = response.read()
            done = perf_counter()
            reply = json.loads(raw)
            choice = reply["choices"][0]
            answer = choice["message"]["content"]
            if choice["finish_reason"] != "stop" or answer not in allowed:
                raise ValueError(f"Invalid reply: {choice!r}")
            selected = None if answer == "NONE" else window[int(answer)-1]["step"]
            row = dict(frames=[r["step"] for r in window], answer=answer, selected_frame=selected,
                       request_s=round(done-sent,4), end_to_end_s=round(done-start,4), raw_response=reply)
            log.write(json.dumps(row,ensure_ascii=False)+"\n")
            log.flush()


if __name__ == "__main__":
    main()
