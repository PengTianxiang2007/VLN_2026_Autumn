"""Build a bilingual offline checkpoint replay from the RxR30 two-slider replay."""
import base64
import json
from pathlib import Path

from . import run

HERE, OUT, ROOT = run.HERE, run.OUT, run.ROOT
PROMPTS_ZH = [
    "对每张有编号的图像，判断机器人能否从画面中的位置选择不同路径，通往不同空间。\n\n回退点必须符合以下规则。\n1. 如果画面只显示一个房间的内部，就不能作为回退点。\n2. 如果机器人仍在房间内，比如卧室、厕所、厨房等，画面中只能确认一个通往房间外的出口，则这张图片不能作为回退点，即使透过这个出口能看到其他空间。\n\n如果一张或多张图像符合条件，输出最清楚地展示这一选择的图像编号。如果都不符合，输出 NONE。只输出编号或 NONE。",
    "你将看到按时间顺序排列的两张图片。PREVIOUS 是之前选定的回退点，CURRENT 是新选出的回退点。对于每张图片，请考虑机器人能选择哪些支路通往不同空间。\n\n如果两张图片显示同一局部选路区域，且 PREVIOUS 中可见的每条支路都能在 CURRENT 中辨认出来，输出 same。CURRENT 可以显示额外的支路。\n\n如果两张图片显示不同的选路区域，或 PREVIOUS 中任何一条可见支路在 CURRENT 中缺失或无法有把握地匹配，输出 different。\n\n只输出 same 或 different。"]


def read(path):
    return json.loads(path.read_bytes())


def compact(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":")).replace("</","<\\/")


def variant(retained, pairs):
    return dict(nodes=retained,pairs=[dict(previous=r["previous"],current=r["current"],
                answer=r["answer"],seconds=r["end_to_end_s"]) for r in pairs])


def embed(path, mime):
    return "data:image/"+mime+";base64,"+base64.b64encode(path.read_bytes()).decode("ascii")


PANEL = """
<section class="panel"><div class="sectionHead"><h2 data-zh="回退点判定" data-en="Checkpoint decisions"></h2><select id="version"></select></div>
<div class="noteBody"><p id="nodeCount"></p><p><strong id="nodeHere"></strong></p>
<label><input type="checkbox" checked id="drawCheckpoints"><span data-zh="在地图上显示本版全部有效节点" data-en="Show all retained checkpoints on the map"></span></label><div id="nodeList" class="review"></div>
<h3 data-zh="此帧之前及此帧已完成判断的有效节点" data-en="Checkpoints confirmed by this frame"></h3><p id="stateAtFrame"></p>
<h3 data-zh="当前帧所属窗口 · 六图选点" data-en="Window containing this frame · selection"></h3><p id="windowDetail"></p><div class="review" id="windowInputs"></div>
<h3 data-zh="该窗口的双图去重" data-en="Pairwise comparison for this window"></h3><p id="pairDetail"></p><div class="review" id="pairInputs"></div>
<details><summary data-zh="两轮提示词" data-en="Prompts for both calls"></summary><p style="white-space:pre-line" id="firstPrompt"></p><hr><p style="white-space:pre-line" id="secondPrompt"></p></details>
<details><summary data-zh="逐帧复核意见" data-en="Frame review notes"></summary><textarea id="reviewNote" rows="3"></textarea>
<button id="exportNotes" data-zh="导出复核意见" data-en="Export review notes"></button></details></div></section>
"""


def main():
    summary=read(OUT/"summary.json")["results"]
    archive=Path(read(ROOT/"outputs/recovery_ablation/rxr30/run_20261127_01/manifest.json")["image_root"])
    media=archive.parents[3]/"outputs/crossing_analysis/rxr_seed2_400/run_20261123_01/exports/random30_20261123_01"
    cases=json.loads((media/"cases.js").read_text().split("=",1)[1].strip().removesuffix(";"))
    assert [c["id"] for c in cases]==[r["episode_id"] for r in summary]
    prompts=list(zip(PROMPTS_ZH,[run.previous.SELECT.read_text(),run.previous.COMPARE.read_text()]))
    html=(ROOT/"core/rxr_branch_replay.html").read_text()
    html=html.replace("RxR-CE 错选支路回放","RxR30 · 回退点识别").replace("RxR-CE wrong-branch replay","RxR30 · Checkpoint detection")
    html=html.replace("RxR-CE · 错选支路回放","RxR30 · 回退点识别").replace("RxR-CE · Wrong-branch replay","RxR30 · Checkpoint detection")
    html=html.replace("原版 StreamVLN · 80 条明确错选中随机抽取 30 条","30 条原版失败轨迹 · 六帧选点，重复时保留前帧")
    html=html.replace("Original StreamVLN · 30 randomly sampled from 80 confirmed wrong-branch failures","30 failed original trajectories · six-frame selection, keep the earlier duplicate")
    html=html.replace('<div class="notes">',PANEL+'<div class="notes">',1)
    html=html.replace('(i+1)+"/"+CASES.length','c.tag+" / "+CASES.length')
    html=html.replace("rgb();map();","checkpointPanel();rgb();map();")
    html=html.replace('const pos=item.pose[step];','if(byId("drawCheckpoints").checked)for(const n of chosen().nodes)marker(item.pose[n],"F"+n,"#8d2672",7);\n  const pos=item.pose[step];')
    html=html.replace('const url="assets/"+item.id+"/"+Math.floor(step/9)+".jpg";','const url=item.sheets[Math.floor(step/9)];')
    html=html.replace('url==="assets/"+item.id+"/"+Math.floor(step/9)+".jpg"','url===item.sheets[Math.floor(step/9)]')
    html=html.replace('floor.src="assets/"+c.id+"/floor.png"','floor.src=c.mapImage')
    html=html.replace('(c.review?.ready??c.review?.to??c.decision)','0')
    html=html.replace("select(CASES.find(c=>c.review)||CASES[0]);",(HERE/"replay.js").read_text()+"\nselect(CASES[0]);")
    before,after=html.split('<script src="cases.js"></script>')
    dest=OUT/"exports"/"replay_01"
    dest.mkdir(parents=True,exist_ok=False)
    with (dest/"index.html").open("x") as htmlfile:
        htmlfile.write(before+"<script>const PROMPTS="+compact(prompts)+";const CASES=[")
        for index,(c,r) in enumerate(zip(cases,summary)):
            case=r["case"]
            folder=OUT/case
            assert len(c["pose"])==r["frames"]
            c["tag"],c["rawCount"]=case,len(r["candidates"])
            c["windows"]=[dict(frames=s["frames"],selected=s["selected_frame"],answer=s["answer"],seconds=s["end_to_end_s"]) for s in run.rows(folder/"selection.jsonl")]
            c["variants"]=dict(earlier=variant(r["retained"],run.rows(folder/"comparisons.jsonl")))
            historical=run.old_calls(case)
            if historical:
                result=(run.previous.OUT/case/"result.json" if case!="C04" else OUT.with_name("run_20261130_c04_pair_keep_current_01")/"result.json")
                c["variants"]["later"]=variant(read(result)["retained"],run.rows(historical[1]))
            images=media/"assets"/c["id"]
            c["mapImage"]=embed(images/"floor.png","png")
            c["sheets"]=[embed(images/f"{i}.jpg","jpeg") for i in range((r["frames"]+8)//9)]
            htmlfile.write(("," if index else "")+compact(c))
        htmlfile.write("];</script>"+after)
    print(dest/"index.html",flush=True)


if __name__=="__main__":
    main()
