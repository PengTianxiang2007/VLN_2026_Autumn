"""Export the explicit-verdict RxR30 run on the bilingual checkpoint replay template."""
import base64
import json
import re
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
OUT = ROOT / 'outputs' / HERE.relative_to(ROOT / 'experiments')
RUN = OUT.parents[1]
TEMPLATE = RUN.parent / 'run_20261201_prefix_c19_c23_01/exports/progress_20261201_01/online/index.html'
MEDIA = ROOT / 'outputs/visualization_publishing/rxr30_checkpoints_keep_earlier_20261201_01'
PROMPT_ZH = """你会收到原始导航指令、本段开始时已经完成的指令部分，以及按时间顺序排列的图像。第一张图显示本段的起点，最后一张图显示本段的终点。

结合此前的进度和这些图像，判断机器人在这一段是否遵循了指令。

如果偏航，只输出“偏航”。

如果未偏航，第一行输出“未偏航”，第二行输出截至最后一张图时已完成的指令前缀。从原始指令开头逐字复制，直到当时已完成的最后一个动作为止。如果没有完成新的动作，原样重复此前的前缀。"""

def read(p):
    return json.loads(p.read_bytes())

def main():
    page = TEMPLATE.read_text()
    cases = json.loads(page.split('const CASES=',1)[1].split(';</script>',1)[0])
    summary = read(RUN/'summary.json')
    tasks = {t['case']:t for t in read(RUN/'plan.json')['tasks']}
    endings = read(HERE/'prefix_ends.json')
    data = {}
    for c in cases:
        tag = c['tag']
        task = tasks[tag]
        assert str(c['id'])==str(task['episode_id']) and len(c['pose'])==task['terminal']+1
        zh,en = c['instruction']
        original=read(RUN/tag/'instruction.json')
        assert ''.join(en.split())==''.join(original.split())
        en=c['instruction'][1]=original
        rows = [json.loads(line) for line in (RUN/tag/'calls.jsonl').read_text().splitlines()]
        assert len(rows)==summary['cases'][tag]['calls']
        anchors = iter(endings.get(tag,[]))
        prev=''; end=0; turns=[]
        for r in rows:
            prefix = r['committed_progress']
            assert r['progress_at_A']==prev and en.startswith(prefix) and prefix.startswith(prev)
            assert r['answer']==('偏航' if r['deviated'] else '未偏航\n'+prefix)
            if prefix!=prev:
                anchor = next(anchors)
                end = zh.index(anchor,end)+len(anchor)
            translated=zh[:end]
            if tag=='C09' and prefix.endswith('between the wooden cabinet and the dining table'):
                translated+='走。'
            if tag=='C22' and prefix.endswith('forward and'):
                translated+='，然后'
            turns.append(dict(start=r['A'],node=r['B'],terminal=r['terminal'],available=r['available_at'],
                frames=[x['frame'] for x in r['images']],seconds=r['end_to_end_s'],deviated=r['deviated'],
                answer=r['answer'],text=[translated,prefix]))
            prev=prefix
        assert next(anchors,None) is None
        data[tag]=turns
    assert len(data)==summary['planned']==30 and sum(map(len,data.values()))==135
    start=page.index('const CASES=')+len('const CASES=')
    stop=page.index(';</script>',start)
    page=page[:start]+json.dumps(cases,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')+page[stop:]
    def replace(old,new):
        nonlocal page
        assert page.count(old)==1,old
        page=page.replace(old,new,1)
    start=page.index('const progressAtNodes=')
    stop=page.index('</script>',start)
    prompt=next((RUN/'source').rglob('prompt_en.txt')).read_text()
    page=page[:start]+'const JUDGE_PROMPT='+json.dumps([PROMPT_ZH,prompt],ensure_ascii=False)+';\nconst progressAtNodes='+json.dumps(data,ensure_ascii=False)+';\n'+(HERE/'progress.js').read_text()+'\n'+page[stop:]
    replace('<p id="progressText" dir="auto"></p>', '''<p id="progressText" dir="auto"></p>
<div id="resultBox" hidden><details><summary data-zh="本段模型回答与输入帧" data-en="Model response and input frames"></summary><pre style="white-space:pre-wrap" id="answerText"></pre><div id="judgeFrames" class="review"></div></details></div>
<details><summary data-zh="偏航判定提示词" data-en="Deviation review prompt"></summary><p style="white-space:pre-line" id="judgePrompt"></p></details>
<label><input id="showJudgeAlarm" type="checkbox" checked><span data-zh="在地图上显示本轮报警区间（红色）" data-en="Show this run’s alarm interval on the map (red)"></span></label>''')
    page=page.replace('30 条原版失败轨迹 · 六帧选点，重复时保留前帧','显式偏航判定 · 30 条失败轨迹 · 14 条报警（4 条首段）').replace('30 failed original trajectories · six-frame selection, keep the earlier duplicate','Explicit verdict · 30 failed trajectories · 14 alarms (4 on the first segment)')
    replace('c.tag+" / "+CASES.length','c.tag+" · "+(progressAtNodes[c.tag].at(-1).deviated?L("报警","Alarm"):L("全程未报警","No alarm"))')
    page=re.sub(r"^  if\(item\.variants\.later\).*?;\n","",page,flags=re.M)
    replace('const end=progressAtNodes[item.tag]?.at(-1);','''const end=progressAtNodes[item.tag].at(-1);
  if(end.deviated && byId("showJudgeAlarm").checked){
    line(item.pose.slice(end.start,end.node+1),"#cb163d",5);
    marker(item.pose[end.node],"! F"+end.node,"#a0092b",7);
  }''')
    replace('if(end?.terminal && byId("drawCheckpoints").checked && !chosen().nodes.includes(end.node))','if(byId("drawCheckpoints").checked && !chosen().nodes.includes(item.pose.length-1))')
    replace('marker(item.pose[end.node],L("终","T")+" F"+end.node','marker(item.pose.at(-1),L("终","T")+" F"+(item.pose.length-1)')
    pattern=re.compile(r'\.\./rxr30_checkpoints_keep_earlier_20261201_02/(assets/([0-9a-f]{64})\.(?:jpg|png))')
    assert set(m[0] for m in pattern.findall(page))==set(read(MEDIA/'online_manifest.json')['assets'])
    OUT.mkdir(parents=True,exist_ok=False)
    (OUT/'online').mkdir()
    (OUT/'online/index.html').write_text(page)
    with (OUT/'index.html').open('xb') as f:
        pos=0
        for m in pattern.finditer(page):
            blob=(MEDIA/m[1]).read_bytes()
            assert sha256(blob).hexdigest()==m[2]
            mime=b'jpeg' if m[1].endswith('.jpg') else b'png'
            f.write(page[pos:m.start()].encode())
            f.write(b'data:image/'+mime+b';base64,'+base64.b64encode(blob))
            pos=m.end()
        f.write(page[pos:].encode())

if __name__=='__main__':
    main()
