"""Review C04 in order, sending the last selected image as an unnumbered reference."""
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
    out = root / "outputs" / here.relative_to(root / "experiments")
    source = out.with_name("run_20261130_c04_rules2_en6_01") / "plan.json"
    prior = json.loads(source.read_text())
    assert prior["case"] == "C04" and prior["episode_id"] == "6858"
    capture = Path(prior["capture"])
    prompt_file = here / "prompt_en.txt"
    prompt = prompt_file.read_text()
    out.mkdir(parents=True, exist_ok=False)
    plan = dict(prior, started=datetime.now(timezone.utc).isoformat(), source_plan=str(source),
                source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__), prompt_file, source)})
    (out/"plan.json").write_text(json.dumps(plan,indent=2))
    opener = build_opener(ProxyHandler({}))
    previous = None
    with (out/"calls.jsonl").open("x") as log:
        for frames in prior["frames"]:
            start = perf_counter()
            images = [] if previous is None else [("PREVIOUS", previous)]
            images.extend((f"Photo {i}", frame) for i,frame in enumerate(frames,1))
            content = []
            refs = []
            for label, frame in images:
                data = (capture/f"{frame:04d}.png").read_bytes()
                url = "data:image/png;base64," + base64.b64encode(data).decode("ascii")
                content.extend([dict(type="text",text=label),dict(type="image_url",image_url=dict(url=url))])
                refs.append(dict(label=label,frame=frame,sha256=sha256(data).hexdigest()))
            numbers = [str(i) for i in range(1,len(frames)+1)]
            allowed = ["NONE", *numbers]
            if previous is not None:
                allowed.extend(n + " same" for n in numbers)
            body = dict(model=prior["model"],temperature=0,seed=prior["seed"],max_tokens=6,
                        chat_template_kwargs={"enable_thinking":False},structured_outputs={"choice":allowed},
                        messages=[dict(role="system",content=prompt),dict(role="user",content=content)])
            request = Request(prior["endpoint"],data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
            sent = perf_counter()
            with opener.open(request,timeout=120) as response:
                raw = response.read()
            done = perf_counter()
            reply = json.loads(raw)
            choice = reply["choices"][0]
            answer = choice["message"]["content"]
            if choice["finish_reason"] != "stop" or answer not in allowed:
                raise ValueError(f"Invalid reply: {choice!r}")
            number, _, relation = answer.partition(" ")
            selected = None if number == "NONE" else frames[int(number)-1]
            row = dict(frames=frames, previous_frame=previous, images=refs, answer=answer,
                       selected_frame=selected, same=relation=="same", request_s=round(done-sent,4),
                       end_to_end_s=round(done-start,4), raw_response=reply)
            log.write(json.dumps(row,ensure_ascii=False)+"\n")
            log.flush()
            if selected is not None:
                previous = selected


if __name__ == "__main__":
    main()
