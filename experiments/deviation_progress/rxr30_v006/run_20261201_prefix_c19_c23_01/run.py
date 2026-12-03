"""Judge adjacent retained RxR nodes using the completed verbatim instruction prefix."""
import base64
import json
import re
import shutil
import subprocess
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from urllib.request import Request

from core import rxr_node_deviation
from experiments.crossing_checkpoint.rxr_qwen_direct.run_20261130_c01_c03_keep_current_01.run import OPENER, save

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT/"experiments") / "attempt_02"
NODES = ROOT / "outputs/crossing_checkpoint/rxr_qwen_direct/run_20261201_rxr30_keep_previous_01"
PROMPT = HERE / "prompt_en.txt"


def read(path):
    return json.loads(path.read_bytes())


def prefix_grammar(instruction, progress):
    if not instruction.startswith(progress):
        raise ValueError("Progress must be a verbatim instruction prefix")
    quote = lambda text: json.dumps(text, ensure_ascii=False)
    rules = ['root ::= "偏航" | '+quote("未偏航\n"+progress)+' p0']
    start = len(progress)
    stops = [m.end() for m in re.finditer(r"\w+|[^\s\w]", instruction) if m.end() > start]
    for i, end in enumerate(stops):
        rules.append(f'p{i} ::= "" | '+quote(instruction[start:end])+f" p{i+1}")
        start = end
    rules.append(f'p{len(stops)} ::= ""')
    return "\n".join(rules)


def judge(config, prompt, instruction, progress, capture, frames):
    start = perf_counter()
    context = {"original_instruction": instruction, "completed_prefix_at_A": progress}
    content = [dict(type="text", text=json.dumps(context, ensure_ascii=False))]
    images = []
    for frame in frames:
        data = (capture/f"{frame:04d}.png").read_bytes()
        images.append(dict(frame=frame, sha256=sha256(data).hexdigest()))
        content.append(dict(type="image_url", image_url=dict(url="data:image/png;base64,"+base64.b64encode(data).decode())))
    body = dict(model=config["model"], seed=config["seed"], temperature=0, max_tokens=512,
                chat_template_kwargs={"enable_thinking":False}, structured_outputs={"grammar":prefix_grammar(instruction,progress)},
                messages=[dict(role="system",content=prompt),dict(role="user",content=content)])
    req = Request(config["endpoint"], data=json.dumps(body).encode(), headers={"Content-Type":"application/json"})
    sent = perf_counter()
    with OPENER.open(req, timeout=180) as response:
        raw = response.read()
    received = perf_counter()
    reply = json.loads(raw)
    choice = reply["choices"][0]
    answer = choice["message"]["content"]
    if choice["finish_reason"] != "stop" or not (answer == "偏航" or answer.startswith("未偏航\n")):
        raise ValueError(f"Invalid model output: {choice!r}")
    deviated = answer == "偏航"
    updated = progress if deviated else answer.split("\n", 1)[1]
    if not updated.startswith(progress) or not instruction.startswith(updated):
        raise ValueError("Returned progress does not extend the prior verbatim prefix")
    return dict(images=images, progress_at_A=progress, answer=answer, deviated=deviated,
                committed_progress=updated, raw_response=reply, request_s=received-sent, end_to_end_s=perf_counter()-start)


def main():
    OUT.mkdir(parents=True,exist_ok=False)
    config=read(NODES/"plan.json")
    prompt=PROMPT.read_text()
    cases=["C19","C23"]
    plan=dict(cases=cases,model=config["model"],endpoint=config["endpoint"],seed=config["seed"],
              habitat_seed=config["habitat_seed"],git_head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
              scheduled={},source_sha256={})
    for p in (Path(__file__),PROMPT,Path(rxr_node_deviation.__file__),NODES/"plan.json",
              *(NODES/case/"result.json" for case in cases)):
        dest=OUT/"source"/p.relative_to(ROOT)
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,dest)
        plan["source_sha256"][str(p.relative_to(ROOT))]=sha256(p.read_bytes()).hexdigest()
    for case in cases:
        source=read(NODES/case/"result.json")
        terminal=source["frames"]-1
        capture=Path(config["captures"][source["episode_id"]])
        trace_last=json.loads((capture/"trace.jsonl").read_text().splitlines()[-1])
        assert trace_last["step"]==terminal and trace_last["terminal"]
        nodes=sorted(set(source["retained"]+[terminal]))
        plan["scheduled"][case]=dict(episode_id=source["episode_id"],nodes=nodes,terminal=terminal,capture=str(capture))
    save(OUT/"plan.json",plan)
    start=perf_counter()
    summary={}
    for case,settings in plan["scheduled"].items():
        capture=Path(settings["capture"])
        instruction=read(capture/"episode.json")["instruction"].strip()
        terminal=settings["terminal"]
        folder=OUT/case
        folder.mkdir()
        save(folder/"instruction.json",instruction)
        previous,progress=0,""
        calls=[]
        case_start=perf_counter()
        with (folder/"calls.jsonl").open("x") as log:
            for current in settings["nodes"]:
                frames=list(dict.fromkeys(rxr_node_deviation.uniform_eight(previous,current)))
                row=judge(config,prompt,instruction,progress,capture,frames)
                row.update(A=previous,B=current,terminal=current==terminal,
                           available_at=terminal if current==terminal else min(current//6*6+5,terminal))
                log.write(json.dumps(row,ensure_ascii=False)+"\n")
                log.flush()
                print(case,previous,current,row["answer"].splitlines()[0],round(row["end_to_end_s"],3),flush=True)
                calls.append(row)
                if row["deviated"]:
                    break
                previous,progress=current,row["committed_progress"]
        summary[case]=dict(calls=len(calls),last_B=calls[-1]["B"],deviated=calls[-1]["deviated"],
                           terminal_reviewed=calls[-1]["terminal"],case_wall_s=perf_counter()-case_start)
        save(folder/"result.json",summary[case])
    save(OUT/"summary.json",dict(cases=summary,wall_s=perf_counter()-start))


if __name__=="__main__":
    main()
