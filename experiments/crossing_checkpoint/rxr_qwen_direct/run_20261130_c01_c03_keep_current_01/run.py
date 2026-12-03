"""Apply the C04 two-stage checkpoint protocol to frozen RxR30 cases C01 to C03."""
import base64
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter
from urllib.request import ProxyHandler, Request, build_opener

from ..run_20261130_c04_pair_keep_current_01 import run as dedup

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT/"experiments")
SELECT = HERE.with_name("run_20261130_c04_rules2_en6_02") / "prompt_en.txt"
COMPARE = HERE.with_name("run_20261130_c04_pair_only_01") / "prompt_en.txt"
COHORT = ROOT/"experiments/crossing_analysis/rxr_seed2_400/run_20261123_01/exports/random30_20261123_01/sample.json"
OPENER = build_opener(ProxyHandler({}))


def save(path, value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n")


def ask(config, prompt, capture, images, allowed):
    start = perf_counter()
    content, refs = [], []
    for label, frame in images:
        data = (capture/f"{frame:04d}.png").read_bytes()
        url = "data:image/png;base64," + base64.b64encode(data).decode("ascii")
        content.extend([dict(type="text", text=label), dict(type="image_url",image_url=dict(url=url))])
        refs.append(dict(label=label,frame=frame,sha256=sha256(data).hexdigest()))
    body = dict(model=config["model"], temperature=0, seed=config["seed"], max_tokens=6,
                chat_template_kwargs={"enable_thinking":False}, structured_outputs={"choice":allowed},
                messages=[dict(role="system",content=prompt),dict(role="user",content=content)])
    request = Request(config["endpoint"], data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
    sent = perf_counter()
    with OPENER.open(request,timeout=120) as response:
        raw = response.read()
    done = perf_counter()
    reply = json.loads(raw)
    choice = reply["choices"][0]
    answer = choice["message"]["content"]
    if choice["finish_reason"] != "stop" or answer not in allowed:
        raise ValueError(f"Invalid response: {choice!r}")
    return dict(images=refs,answer=answer,request_s=round(done-sent,4),end_to_end_s=round(done-start,4),raw_response=reply)


def run_case(name, eid, capture, config, prompts):
    folder = OUT/name
    folder.mkdir()
    episode = json.loads((capture/"episode.json").read_text())
    trace = [json.loads(line) for line in (capture/"trace.jsonl").read_text().splitlines()]
    assert str(episode["episode_id"]) == eid and trace[-1]["terminal"]
    frames = [r["step"] for r in trace]
    assert frames == list(range(len(trace)))
    windows = [frames[i:i+6] for i in range(0,len(frames),6)]
    candidates, comparisons = [], []
    with (folder/"selection.jsonl").open("x") as selections, (folder/"comparisons.jsonl").open("x") as pairs:
        for window in windows:
            numbers = [str(i) for i in range(1,len(window)+1)]
            row = ask(config,prompts[0],capture,[(f"Photo {i}",f) for i,f in enumerate(window,1)],numbers+["NONE"])
            answer = row["answer"]
            candidate = None if answer == "NONE" else window[int(answer)-1]
            selections.write(json.dumps(dict(row,frames=window,selected_frame=candidate))+"\n")
            selections.flush()
            if candidate is None:
                continue
            if candidates:
                previous = candidates[-1]
                decision = ask(config,prompts[1],capture,[("PREVIOUS",previous),("CURRENT",candidate)],["same","different"])
                decision.update(previous=previous,current=candidate)
                pairs.write(json.dumps(decision)+"\n")
                pairs.flush()
                comparisons.append(decision)
            candidates.append(candidate)
    retained, decisions = dedup.reduce_pairs(candidates,comparisons)
    result = dict(case=name, episode_id=eid, frame_count=len(frames), windows=len(windows), candidates=candidates,
                  retained=retained,same_pairs=[[r["previous"],r["current"]] for r in comparisons if r["answer"]=="same"],
                  comparisons=len(comparisons), decisions=decisions)
    save(folder/"result.json",result)
    print(name,"finished",len(candidates),"candidates;",len(retained),"retained",flush=True)
    return result


def main():
    config = json.loads((OUT.with_name("run_20261130_c04_rules2_en6_02")/"plan.json").read_text())
    archive = Path(json.loads((ROOT/"outputs/recovery_ablation/rxr30/run_20261127_01/manifest.json").read_text())["image_root"])
    ids = json.loads(COHORT.read_text())["episode_ids"][:3]
    assert ids == ["837","1825","1504"]
    scores = {str(row["episode_id"]):row for row in map(json.loads,(archive/"result.json").read_text().splitlines())}
    captures = {eid:archive/scores[eid]["capture"] for eid in ids}
    OUT.mkdir(parents=True,exist_ok=False)
    sources = (Path(__file__),SELECT,COMPARE,Path(dedup.__file__),COHORT)
    save(OUT/"plan.json",dict(episodes=ids,model=config["model"],endpoint=config["endpoint"],seed=config["seed"],
         habitat_seed=100,captures={eid:str(p) for eid,p in captures.items()},started=datetime.now(timezone.utc).isoformat(),
         source_sha256={str(p.relative_to(ROOT)):sha256(p.read_bytes()).hexdigest() for p in sources}))
    prompts = (SELECT.read_text(),COMPARE.read_text())
    results = [run_case(f"C{i:02d}",eid,captures[eid],config,prompts) for i,eid in enumerate(ids,1)]
    save(OUT/"summary.json",results)


if __name__ == "__main__":
    main()
