"""Offline node review with a verbatim completed prefix and a segment instruction quote."""
import base64
import json
import re
import shutil
import subprocess
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from urllib.request import Request

from ..run_20261201_prefix_c19_c23_01 import run as prior

HERE = Path(__file__).resolve().parent
OUT = prior.ROOT / "outputs" / HERE.relative_to(prior.ROOT / "experiments")
FIRST = "未偏航\n已完成的语义进度："
SECOND = "\n本段对应的指令："


def grammar(instruction, completed):
    quote = lambda s: json.dumps(s, ensure_ascii=False)
    _, *prefix = prior.prefix_grammar(instruction, completed).splitlines()
    rules = ['root ::= "偏航" | ' + quote(FIRST+completed) + ' p0 ' + quote(SECOND) + ' segment', *prefix]
    tokens = list(re.finditer(r"\w+(?:['’]\w+)*|[^\w\s]", instruction))
    starts = []
    for i, tok in enumerate(tokens):
        if re.match(r"\w", tok.group()):
            starts.append(quote(tok.group()) + f" tail{i+1}")
        if i:
            rules.append(f'tail{i} ::= "" | ' + quote(instruction[tokens[i-1].end():tok.end()]) + f' tail{i+1}')
    rules.extend([f'tail{len(tokens)} ::= ""', 'segment ::= ' + ' | '.join(starts)])
    return "\n".join(rules)


def judge(cfg, prompt, instruction, progress, capture, frames):
    start = perf_counter()
    context = {"original_instruction":instruction, "completed_instruction_at_start":progress}
    content = [dict(type="text", text=json.dumps(context, ensure_ascii=False))]
    images = []
    for frame in frames:
        data = (capture / f"{frame:04d}.png").read_bytes()
        images.append(dict(frame=frame,sha256=sha256(data).hexdigest()))
        content.append(dict(type="image_url",image_url=dict(url="data:image/png;base64,"+base64.b64encode(data).decode())))
    body = dict(model=cfg["model"], seed=cfg["seed"], temperature=0, max_tokens=512,
                chat_template_kwargs={"enable_thinking":False}, structured_outputs={"grammar":grammar(instruction,progress)},
                messages=[dict(role="system",content=prompt),dict(role="user",content=content)])
    req = Request(cfg["endpoint"],data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
    sent = perf_counter()
    with prior.OPENER.open(req,timeout=180) as response:
        raw = response.read()
    received = perf_counter()
    reply = json.loads(raw)
    choice = reply["choices"][0]
    answer = choice["message"]["content"]
    deviated = answer == "偏航"
    updated, segment = progress, None
    if not deviated:
        if not answer.startswith(FIRST):
            raise ValueError(f"Invalid verdict: {answer!r}")
        updated, segment = answer[len(FIRST):].split(SECOND)
        if not updated.startswith(progress) or not instruction.startswith(updated) or not segment or segment not in instruction:
            raise ValueError(f"Invalid verbatim fields: {answer!r}")
    if choice["finish_reason"] != "stop":
        raise ValueError(f"Incomplete reply: {choice!r}")
    return dict(images=images,progress_at_A=progress,answer=answer,deviated=deviated,
                committed_progress=updated,segment_instruction=segment,raw_response=reply,
                request_s=received-sent,end_to_end_s=perf_counter()-start)


def main():
    baseline = prior.read(prior.OUT/"plan.json")
    prompt_path = HERE/"prompt_en.txt"
    prompt = prompt_path.read_text()
    OUT.mkdir(parents=True,exist_ok=False)
    plan = {k:baseline[k] for k in ("cases","model","endpoint","seed","habitat_seed","scheduled")}
    plan["git_head"] = subprocess.check_output(["git","rev-parse","HEAD"],cwd=prior.ROOT,text=True).strip()
    plan["source_sha256"] = {}
    for p in (Path(__file__),prompt_path,Path(prior.__file__),Path(prior.rxr_node_deviation.__file__),prior.OUT/"plan.json"):
        rel = p.relative_to(prior.ROOT)
        dest = OUT/"source"/rel
        dest.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(p,dest)
        plan["source_sha256"][str(rel)] = sha256(p.read_bytes()).hexdigest()
    prior.save(OUT/"plan.json",plan)
    start=perf_counter()
    cases={}
    for name in plan["cases"]:
        task=plan["scheduled"][name]
        capture=Path(task["capture"])
        terminal=task["terminal"]
        instruction=prior.read(capture/"episode.json")["instruction"].strip()
        folder=OUT/name
        folder.mkdir()
        prior.save(folder/"instruction.json",instruction)
        previous, progress = 0, ""
        case_start=perf_counter()
        with (folder/"calls.jsonl").open("x") as log:
            for count, current in enumerate(task["nodes"],1):
                frames=list(dict.fromkeys(prior.rxr_node_deviation.uniform_eight(previous,current)))
                row=judge(plan,prompt,instruction,progress,capture,frames)
                row.update(A=previous,B=current,terminal=current==terminal,available_at=min((current//6)*6+5,terminal))
                log.write(json.dumps(row,ensure_ascii=False)+"\n")
                log.flush()
                print(name,previous,current,row["answer"].splitlines()[0],round(row["end_to_end_s"],3),flush=True)
                if row["deviated"]:
                    break
                previous,progress=current,row["committed_progress"]
        cases[name]=dict(calls=count,last_B=current,deviated=row["deviated"],terminal_reviewed=current==terminal,
                         case_wall_s=perf_counter()-case_start)
        prior.save(folder/"result.json",cases[name])
    prior.save(OUT/"summary.json",dict(cases=cases,wall_s=perf_counter()-start))


if __name__=="__main__":
    main()
