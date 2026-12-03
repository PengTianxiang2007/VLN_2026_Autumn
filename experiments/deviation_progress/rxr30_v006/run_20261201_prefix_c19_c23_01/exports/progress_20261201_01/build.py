"""Add recorded node progress to the published, bilingual RxR30 checkpoint replay."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
OUT = ROOT/"outputs"/HERE.relative_to(ROOT/"experiments")
CALLS = OUT.parents[1]/"attempt_02"
PUBLISH = ROOT/"outputs/visualization_publishing"
BASE = PUBLISH/"rxr30_checkpoints_keep_earlier_20261201_01"
RECEIPT = PUBLISH/"publish_20261201_021058_229810/publication.json"

# End phrases pair the model's verbatim English prefixes with the corresponding
# boundaries in the original replay's complete Chinese instruction translations.
ENDS = {
    "C19":[("between the white couch and the sofa.","另一张沙发之间开始走。"),
           ("enter into the kitchen.","直走，进入厨房。"),
           ("till you reach the end.","经过所有的门，直到尽头。"),
           ("you can see a walk way.","从那里向左转，能看到一条走道。")],
    "C23":[("you could see three arches.","可以看到三座拱门。"),
           ("Walk into the middle arch.","走进中间那座拱门。"),
           ("walk towards the dining table.","朝餐桌走。")],
}


def read_json(path):
    return json.loads(path.read_bytes())


def translations(case, instruction, english):
    if not english:
        return ""
    zh, en = instruction
    if not en.startswith(english):
        raise ValueError(f"{case}: output is not a prefix of its instruction")
    ending, = [chinese for original, chinese in ENDS[case] if english.endswith(original)]
    if zh.count(ending) != 1:
        raise ValueError(f"{case}: ambiguous Chinese prefix boundary")
    return zh[:zh.index(ending)+len(ending)]


def render(base):
    cases = json.loads(base.split("const CASES=",1)[1].split(";</script>",1)[0])
    cases_by_id = {case["tag"]:case for case in cases}
    progress = {}
    for case in ENDS:
        turns = []
        for line in (CALLS/case/"calls.jsonl").read_text().splitlines():
            row = json.loads(line)
            prefix = row["committed_progress"]
            turns.append(dict(node=row["B"], available=row["available_at"], terminal=row["terminal"],
                              deviated=row["deviated"], seconds=row["end_to_end_s"],
                              text=[translations(case,cases_by_id[case]["instruction"],prefix),prefix]))
        progress[case] = turns
    changes = {
        "</style></head>":(HERE/"layout.css").read_text()+"\n</style></head>",
        '<div class="lang">':'<section class="taskInstruction"><h2 data-zh="原始任务指令" data-en="Navigation instruction"></h2><p id="instruction" dir="auto"></p></section><div class="lang">',
        '<section class="panel"><div class="sectionHead"><h2 data-zh="任务指令" data-en="Navigation instruction"></h2><span class="small" id="instructionLang"></span></div><p class="noteBody" id="instruction"></p></section>':"",
        'set("instructionLang",L("中文译文","Original English"));':"",
        '<canvas id="map"':(HERE/"panel.html").read_text()+'\n<canvas id="map"',
        "checkpointPanel();rgb();map();":"checkpointPanel();renderProgress();rgb();map();",
        "const pos=item.pose[step];":"""const end=progressAtNodes[item.tag]?.at(-1);
  if(end?.terminal && byId("drawCheckpoints").checked && !chosen().nodes.includes(end.node))
    marker(item.pose[end.node],L("终","T")+" F"+end.node,"#8d2672",7);
  const pos=item.pose[step];""",
        "select(CASES[0]);":"const progressAtNodes="+json.dumps(progress,ensure_ascii=False)+";\n"+(HERE/"progress.js").read_text(),
    }
    for old,new in changes.items():
        if base.count(old)!=1:
            raise ValueError(f"Unexpected checkpoint template at {old[:100]}")
        base=base.replace(old,new,1)
    return base


def main():
    manifest=read_json(BASE/"online_manifest.json")
    prior=read_json(RECEIPT)
    media={r["path"]:r["sha256"] for r in prior["files"] if r["path"]!="index.html"}
    if not prior["remote_sha256_verified"] or media!=manifest["assets"]:
        raise ValueError("Media differs from the verified checkpoint replay")
    page=render((BASE/"index.html").read_text())
    pattern=re.compile(r"assets/[0-9a-f]{64}\.(?:jpg|png)")
    if set(pattern.findall(page))!=set(media):
        raise ValueError("Referenced static assets do not match the prior release")
    OUT.mkdir(parents=True,exist_ok=False)
    online=OUT/"online"
    online.mkdir()
    prior_root=prior["url"].rsplit("/",1)[0]
    # Online uses the identical assets already on the publication server.
    # Relative URLs use the same protocol as the page and work with HTTPS proxies.
    shared="../"+prior_root.rsplit("/",1)[-1]+"/"
    (online/"index.html").write_text(pattern.sub(lambda m:shared+m.group(),page))
    with (OUT/"index.html").open("xb") as offline:
        previous=0
        for match in pattern.finditer(page):
            offline.write(page[previous:match.start()].encode())
            file=BASE/match.group()
            blob=file.read_bytes()
            if sha256(blob).hexdigest()!=media[match.group()]:
                raise ValueError("Local replay media mismatch: "+file.name)
            mime=b"jpeg" if file.suffix==".jpg" else b"png"
            offline.write(b"data:image/"+mime+b";base64,"+base64.b64encode(blob))
            previous=match.end()
        offline.write(page[previous:].encode())
    print(online/"index.html",flush=True)


if __name__=="__main__":
    main()
