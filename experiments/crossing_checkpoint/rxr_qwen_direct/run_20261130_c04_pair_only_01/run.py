"""Compare adjacent selected frames without repeating the C04 checkpoint selection."""
import base64
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter
from urllib.request import ProxyHandler, Request, build_opener


def main():
    here = Path(__file__).resolve().parent
    root = here.parents[3]
    out = root / "outputs" / here.relative_to(root/"experiments")
    first = out.with_name("run_20261130_c04_rules2_en6_02")
    source = first/"calls.jsonl"
    plan = json.loads((first/"plan.json").read_text())
    assert plan["case"] == "C04" and plan["episode_id"] == "6858"
    rows = [json.loads(line) for line in source.read_text().splitlines()]
    frames = [r["selected_frame"] for r in rows if r["selected_frame"] is not None]
    assert frames == json.loads((first/"summary.json").read_text())["picks"] and frames == sorted(set(frames))
    prompt_file = here/"prompt_en.txt"
    prompt = prompt_file.read_text()
    out.mkdir(parents=True, exist_ok=False)
    record = dict(first_stage=str(first), frames=frames, case=plan["case"], episode_id=plan["episode_id"],
                  model=plan["model"], endpoint=plan["endpoint"], seed=plan["seed"], capture=plan["capture"],
                  started=datetime.now(timezone.utc).isoformat(),
                  sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),source,prompt_file)})
    (out/"plan.json").write_text(json.dumps(record,indent=2))
    opener = build_opener(ProxyHandler({}))
    with (out/"calls.jsonl").open("x") as log:
        for previous,current in zip(frames,frames[1:]):
            start = perf_counter()
            content, images = [], []
            for label,frame in (("PREVIOUS",previous),("CURRENT",current)):
                data = (Path(plan["capture"])/f"{frame:04d}.png").read_bytes()
                url = "data:image/png;base64," + base64.b64encode(data).decode("ascii")
                content.extend([dict(type="text",text=label),dict(type="image_url",image_url=dict(url=url))])
                images.append(dict(label=label,frame=frame,sha256=sha256(data).hexdigest()))
            body = dict(model=plan["model"],temperature=0,seed=plan["seed"],max_tokens=6,
                        chat_template_kwargs={"enable_thinking":False},structured_outputs={"choice":["same","different"]},
                        messages=[dict(role="system",content=prompt),dict(role="user",content=content)])
            request = Request(plan["endpoint"],data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
            sent = perf_counter()
            with opener.open(request,timeout=120) as response:
                raw = response.read()
            done = perf_counter()
            reply = json.loads(raw)
            choice = reply["choices"][0]
            answer = choice["message"]["content"]
            result = dict(previous=previous,current=current,images=images,answer=answer,raw_response=reply,
                          request_s=round(done-sent,4),end_to_end_s=round(done-start,4))
            log.write(json.dumps(result,ensure_ascii=False)+"\n")
            log.flush()
            if choice["finish_reason"] != "stop" or answer not in ("same","different"):
                raise ValueError(f"Invalid reply: {choice!r}")
            print(previous,current,answer,result["request_s"],flush=True)


if __name__ == "__main__":
    main()
