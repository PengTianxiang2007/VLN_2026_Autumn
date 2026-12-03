"""Ask the resident GPU 1 Qwen one yes/no question on the original C04 F29."""
import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from time import perf_counter
from urllib.request import ProxyHandler, Request, build_opener

here = Path(__file__).resolve().parent
root = here.parents[3]
out = root / "outputs" / here.relative_to(root / "experiments")
prior = json.loads((out.with_name("run_20261130_c04_checkpoint_en6_01") / "plan.json").read_text())
assert prior["case"] == "C04" and prior["episode_id"] == "6858"
out.mkdir(parents=True, exist_ok=False)
image = Path(prior["capture"]) / "0029.png"
prompt = (here / "prompt_en.txt").read_text().strip()
plan = dict(episode="6858", frame=29, image=str(image), prompt=prompt, model=prior["model"],
            endpoint=prior["endpoint"], seed=2, temperature=0, utc=datetime.now(timezone.utc).isoformat(),
            sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (image, here/"prompt_en.txt", Path(__file__))})
(out/"plan.json").write_text(json.dumps(plan, indent=2))
opener = build_opener(ProxyHandler({}))
start = perf_counter()
image_url = "data:image/png;base64," + base64.b64encode(image.read_bytes()).decode("ascii")
body = dict(model=prior["model"], seed=2, temperature=0, max_tokens=6,
            chat_template_kwargs={"enable_thinking": False}, structured_outputs={"choice":["YES","NO"]},
            messages=[dict(role="system",content=prompt),
                      dict(role="user",content=[dict(type="image_url",image_url=dict(url=image_url))])])
request = Request(prior["endpoint"], data=json.dumps(body).encode(), headers={"Content-Type":"application/json"})
sent = perf_counter()
with opener.open(request, timeout=120) as response:
    raw = response.read()
done = perf_counter()
reply = json.loads(raw)
choice = reply["choices"][0]
answer = choice["message"]["content"]
result = dict(answer=answer, request_seconds=round(done-sent,4), end_to_end_seconds=round(done-start,4),raw_response=reply)
(out/"result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
assert choice["finish_reason"] == "stop" and answer in ("YES","NO")
print(answer, result["request_seconds"], result["end_to_end_seconds"])
