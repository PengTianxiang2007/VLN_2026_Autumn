"""Measure a second, instruction-grounded progress turn on the frozen image windows."""
import base64
from collections import defaultdict
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from time import perf_counter
from urllib.request import ProxyHandler, Request, build_opener

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
FIRST = HERE.with_name("run_20261130_c04_3to8_01")
FIRST_OUTPUT = OUT.with_name(FIRST.name)
OPENER = build_opener(ProxyHandler({}))


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def progress(first, plan, instruction, selection_prompt, progress_prompt):
    started = perf_counter()
    content = [dict(type="text", text=selection_prompt)]
    for index, frame in enumerate(first["frames"], 1):
        image = (Path(plan["capture"]) / f"{frame:04d}.png").read_bytes()
        url = "data:image/png;base64," + base64.b64encode(image).decode()
        content.extend([dict(type="text", text=f"照片 {index}"), dict(type="image_url", image_url=dict(url=url))])
    question = "完整导航指令（英文原文）\n" + instruction + "\n\n" + progress_prompt
    messages = [dict(role="user", content=content), dict(role="assistant", content=first["answer"]),
                dict(role="user", content=question)]
    body = dict(model=plan["model"], seed=plan["seed"], temperature=0, max_tokens=256,
                structured_outputs={"regex":r"(无可确认|已[一-鿿，、]{1,70}。)"},
                chat_template_kwargs={"enable_thinking": False}, messages=messages)
    request = Request(plan["endpoint"], data=json.dumps(body,ensure_ascii=False).encode(),
                      headers={"Content-Type":"application/json"})
    send = perf_counter()
    with OPENER.open(request, timeout=120) as response:
        raw = response.read()
    received = perf_counter()
    reply = json.loads(raw)
    choice = reply["choices"][0]
    answer = choice["message"]["content"]
    if choice["finish_reason"] != "stop" or not answer.strip():
        raise ValueError(f"Incomplete progress answer: {choice!r}")
    return dict(frames=first["frames"], end=first["end"], n=first["n"], selected=first["answer"],
                selected_frame=first["selected_frame"], progress=answer,
                selection_request_s=first["request_s"], selection_end_to_end_s=first["end_to_end_s"],
                request_s=round(received-send,4), end_to_end_s=round(received-started,4), raw_response=reply)


def main():
    first_plan = json.loads((FIRST_OUTPUT / "plan.json").read_text())
    episode = json.loads((Path(first_plan["capture"]) / "episode.json").read_text())
    instruction = episode["instruction"]
    assert str(episode["episode_id"]) == "6858" and instruction.strip()
    first_log = FIRST_OUTPUT / "calls.jsonl"
    previous = [json.loads(line) for line in first_log.read_text().splitlines()]
    selection_file = FIRST / "prompt_zh.txt"
    progress_file = HERE / "prompt_zh.txt"
    selection_prompt, progress_prompt = selection_file.read_text(), progress_file.read_text()
    OUT.mkdir(parents=True, exist_ok=False)
    save(OUT / "plan.json", dict(first_stage=str(first_log), instruction=instruction,
         started=datetime.now(timezone.utc).isoformat(), **first_plan,
         file_hashes={str(p.relative_to(ROOT)):sha256(p.read_bytes()).hexdigest()
                      for p in (Path(__file__), selection_file, progress_file, first_log)}))
    groups = defaultdict(list)
    with (OUT / "calls.jsonl").open("x") as log:
        for first in previous:
            row = progress(first, first_plan, instruction, selection_prompt, progress_prompt)
            log.write(json.dumps(row,ensure_ascii=False)+"\n")
            log.flush()
            groups[row["n"]].append(row)
    summary = {}
    for n, rows in sorted(groups.items()):
        summary[n] = dict(calls=len(rows), request_median_s=median(r["request_s"] for r in rows),
                          e2e_median_s=median(r["end_to_end_s"] for r in rows),
                          pair_request_median_s=median(r["request_s"]+r["selection_request_s"] for r in rows),
                          pair_e2e_median_s=median(r["end_to_end_s"]+r["selection_end_to_end_s"] for r in rows))
    save(OUT / "summary.json", summary)


if __name__ == "__main__":
    main()
