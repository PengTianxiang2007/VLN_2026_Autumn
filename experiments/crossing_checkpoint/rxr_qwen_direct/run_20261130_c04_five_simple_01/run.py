"""Run the frozen F29 single-image question on five specified C04 frames."""
import base64
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter
from urllib.request import ProxyHandler, Request, build_opener

here = Path(__file__).resolve().parent
root = here.parents[3]
out = root / "outputs" / here.relative_to(root / "experiments")
prior = json.loads((out.with_name("run_20261130_c04_f29_simple_01") / "plan.json").read_text())
frames = [23, 29, 43, 75, 78]
capture = Path(prior["image"]).parent
prompt_file = here.with_name("run_20261130_c04_f29_simple_01") / "prompt_en.txt"
prompt = prompt_file.read_text().strip()
assert prior["episode"] == "6858" and prompt == prior["prompt"]
out.mkdir(parents=True, exist_ok=False)
files = [Path(__file__), prompt_file, *(capture / f"{f:04d}.png" for f in frames)]
plan = dict(case="C04", episode="6858", frames=frames, capture=str(capture), prompt=prompt,
            model=prior["model"], endpoint=prior["endpoint"], seed=2, temperature=0,
            utc=datetime.now(timezone.utc).isoformat(), sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in files})
(out/"plan.json").write_text(json.dumps(plan, indent=2))
opener = build_opener(ProxyHandler({}))
with (out/"calls.jsonl").open("x") as log:
    for frame in frames:
        start = perf_counter()
        data = (capture/f"{frame:04d}.png").read_bytes()
        image_url = "data:image/png;base64," + base64.b64encode(data).decode("ascii")
        body = dict(model=prior["model"], seed=2, temperature=0, max_tokens=6,
                    chat_template_kwargs={"enable_thinking":False}, structured_outputs={"choice":["YES","NO"]},
                    messages=[dict(role="system",content=prompt),
                              dict(role="user",content=[dict(type="image_url",image_url=dict(url=image_url))])])
        request = Request(prior["endpoint"], data=json.dumps(body).encode(), headers={"Content-Type":"application/json"})
        sent = perf_counter()
        with opener.open(request,timeout=120) as response:
            raw = response.read()
        done = perf_counter()
        reply = json.loads(raw)
        choice = reply["choices"][0]
        answer = choice["message"]["content"]
        row = dict(frame=frame, answer=answer, request_seconds=round(done-sent,4),
                   end_to_end_seconds=round(done-start,4), raw_response=reply)
        log.write(json.dumps(row,ensure_ascii=False)+"\n")
        log.flush()
        assert choice["finish_reason"] == "stop" and answer in ("YES","NO")
        print(frame,answer,row["request_seconds"],flush=True)
