"""Update the prior progress replay with both verbatim fields from this run."""
import base64
import json
import re
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
OUT=ROOT/"outputs"/HERE.relative_to(ROOT/"experiments")
RUN=OUT.parents[1]
OLD=RUN.parent/"run_20261201_prefix_c19_c23_01/exports/progress_20261201_01/online/index.html"
MEDIA=ROOT/"outputs/visualization_publishing/rxr30_checkpoints_keep_earlier_20261201_01"
ENDS={
    "C19":[("a teapoy in front of you.","一张茶几。"),("between the white couch and the sofa.","另一张沙发之间开始走。"),("enter into the kitchen.","直走，进入厨房。"),
           ("till you reach the end.","经过所有的门，直到尽头。"),("see a walk way.","能看到一条走道。"),
           ("that is the end point.","这里就是终点。")],
    "C23":[("and the refrigerator.","面朝烤箱和冰箱。"),("see three arches.","可以看到三座拱门。"),
           ("into the middle arch.","走进中间那座拱门。"),("towards the dining table.","朝餐桌走。"),
           ("behind the table.","餐桌后面的柜子跟前。"),("beside the cabinet.","柜子旁的窗帘附近，"),
           ("This would be your end point.","那里就是终点。")],
}


def quote_translations(tag, instruction):
    chinese, english=instruction
    parts=[]
    a=b=0
    for en,zh in ENDS[tag]:
        end=english.index(en,a)+len(en)
        stop=chinese.index(zh,b)+len(zh)
        parts.append((a,end,b,stop))
        a,b=end,stop
    translations={}
    for i,(a,_,b,_) in enumerate(parts):
        for _,y,_,z in parts[i:]:
            text=chinese[b:z]
            translations[english[a:y].strip()]=text[:-1]+"。" if text.endswith("，") else text
    return translations


def main():
    page=OLD.read_text().replace('data-zh="当前位置的语义进度" data-en="Instruction progress at this position"','data-zh="当前位置的语义进度 · 简化提示词" data-en="Instruction progress at this position · Short prompt"')
    cases=json.loads(page.split("const CASES=",1)[1].split(";</script>",1)[0])
    progress={}
    for tag in ENDS:
        instr=next(c["instruction"] for c in cases if c["tag"]==tag)
        tr=quote_translations(tag,instr)
        rows=[json.loads(line) for line in (RUN/tag/"calls.jsonl").read_text().splitlines()]
        progress[tag]=[dict(node=r["B"],start=r["A"],available=r["available_at"],terminal=r["terminal"],
                        deviated=r["deviated"],seconds=r["end_to_end_s"],
                        text=[tr[r["committed_progress"]],r["committed_progress"]],
                        segment=[tr[r["segment_instruction"]],r["segment_instruction"]] if not r["deviated"] else None)
                       for r in rows]
    start=page.index("const progressAtNodes=")
    stop=page.index(";\n",start)
    page=page[:start]+"const progressAtNodes="+json.dumps(progress,ensure_ascii=False)+page[stop:]
    page=page.replace('<p id="progressText"', '<strong data-zh="截至节点已完成的语义进度" data-en="Completed progress at the node"></strong><p id="progressText"',1)
    insert='<div id="segmentBox" hidden><strong id="segmentLabel"></strong><p id="segmentText"></p></div>'
    page=page.replace('<p id="progressText" dir="auto"></p>', '<p id="progressText" dir="auto"></p>'+insert,1)
    page=page.replace('if(!latest){',"""byId('segmentBox').hidden=!latest?.segment;
  if(latest?.segment){
    set('segmentLabel','F'+latest.start+' → F'+latest.node+' · '+L('这一段对应的指令','Instruction for this segment'));
    set('segmentText',latest.segment[lang]);
  }
  if(!latest){""",1)
    page=page.replace("</style>","#segmentBox{margin-top:8px;padding-top:8px;border-top:1px solid var(--line)}#segmentBox[hidden]{display:none}</style>",1)
    OUT.mkdir(parents=True, exist_ok=False)
    online=OUT/"online"
    online.mkdir()
    (online/"index.html").write_text(page)
    pattern=re.compile(r"\.\./rxr30_checkpoints_keep_earlier_20261201_02/(assets/[0-9a-f]{64}\.(?:jpg|png))")
    assets=json.loads((MEDIA/"online_manifest.json").read_text())["assets"]
    assert set(pattern.findall(page))==set(assets)
    with (OUT/"index.html").open("xb") as f:
        pos=0
        for match in pattern.finditer(page):
            file=MEDIA/match[1]
            mime=b"jpeg" if file.suffix==".jpg" else b"png"
            f.write(page[pos:match.start()].encode())
            f.write(b"data:image/"+mime+b";base64,"+base64.b64encode(file.read_bytes()))
            pos=match.end()
        f.write(page[pos:].encode())


if __name__=="__main__":
    main()
