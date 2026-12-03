"""Time single-choice checkpoint selection on archived native RxR frames."""
import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from statistics import median
from time import perf_counter
from urllib.request import ProxyHandler, Request, build_opener

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
CAPTURE = Path("/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/outputs/reproduction/streamvln_rxr/run_20261123_01/capture/zsNo4HB9uLZ/6858/attempt_krd00ith")
MODEL = "route53-qwen27b"
ENDPOINT = "http://127.0.0.1:49049/v1/chat/completions"
PROMPT = HERE / "prompt_zh.txt"
ENDS = (7, 27, 67)
OPENER = build_opener(ProxyHandler({}))


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def trial(frames, prompt):
    start = perf_counter()
    content = []
    for number, frame in enumerate(frames, 1):
        data = (CAPTURE / f"{frame:04d}.png").read_bytes()
        image_url = "data:image/png;base64," + base64.b64encode(data).decode("ascii")
        content.extend([dict(type="text", text=f"照片 {number}"), dict(type="image_url", image_url=dict(url=image_url))])
    allowed = [str(i) for i in range(1, len(frames)+1)] + ["无"]
    body = dict(model=MODEL, temperature=0, seed=2, max_tokens=6,
                chat_template_kwargs={"enable_thinking": False},
                structured_outputs={"choice": allowed},
                messages=[dict(role="system", content=prompt), dict(role="user", content=content)])
    request = Request(ENDPOINT, data=json.dumps(body, ensure_ascii=False).encode(), headers={"Content-Type":"application/json"})
    send = perf_counter()
    with OPENER.open(request, timeout=120) as response:
        raw = response.read()
    done = perf_counter()
    reply = json.loads(raw)
    choice = reply["choices"][0]
    answer = choice["message"]["content"]
    if choice["finish_reason"] != "stop" or answer not in allowed:
        raise ValueError(f"Invalid reply: {choice!r}")
    return dict(frames=frames, n=len(frames), end=frames[-1], answer=answer,
                selected_frame=None if answer=="无" else frames[int(answer)-1],
                request_s=round(done-send, 4), end_to_end_s=round(done-start, 4),
                raw_response=reply)


def main():
    OUT.mkdir(parents=True, exist_ok=False)
    schedule = [(end, 3 + (i + 2*j) % 6) for i in range(6) for j,end in enumerate(ENDS)]
    prompt = PROMPT.read_text()
    plan = dict(model=MODEL, endpoint=ENDPOINT, capture=str(CAPTURE), seed=2, schedule=schedule,
                utc=datetime.now(timezone.utc).isoformat(),
                sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (PROMPT,Path(__file__))})
    save(OUT/"plan.json", plan)
    rows = []
    with (OUT/"calls.jsonl").open("x") as log:
        for end,n in schedule:
            row = trial(list(range(end-n+1, end+1)), prompt)
            log.write(json.dumps(row, ensure_ascii=False)+"\n")
            log.flush()
            rows.append(row)
    by_count = {}
    for n in range(3,9):
        group = [r for r in rows if r["n"]==n]
        by_count[n] = dict(request_median_s=median(r["request_s"] for r in group),
                           end_to_end_median_s=median(r["end_to_end_s"] for r in group),
                           trials=[{k:r[k] for k in ("end","frames","answer","selected_frame","request_s","end_to_end_s")}
                                   for r in sorted(group,key=lambda r:r["end"])])
    save(OUT/"summary.json", by_count)


if __name__ == "__main__":
    main()
