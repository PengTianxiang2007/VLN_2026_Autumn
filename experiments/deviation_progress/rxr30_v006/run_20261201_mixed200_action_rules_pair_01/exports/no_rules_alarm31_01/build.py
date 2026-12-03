"""Fill the existing bilingual replay with measured mixed200 no-rules decisions."""
import base64
import csv
import json
import re
from pathlib import Path
from media import HERE, ROOT, OUT, RUN, read

def lines(p): return [json.loads(x) for x in p.read_text().splitlines()]
def compact(obj): return json.dumps(obj,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
def translations(file):
    return {k:v.split('|') for k,v in (line.split(' ',1) for line in (HERE/file).read_text().splitlines())}

def main():
    media=read(OUT/'media.json'); cases=[]; progress={}
    base=RUN.parent/'run_20261201_verdict_prefix_dual30_03/exports/replay_01/online/index.html'
    page=base.read_text()
    cohort=read(HERE/'cohort.json')['cases']
    zh=translations('instruction_segments_zh.txt'); english=translations('attribution_en.txt')
    attrfile=ROOT/'experiments/crossing_analysis/rxr_seed2_400/run_20261123_01/attribution.csv'
    with attrfile.open(encoding='utf-8-sig') as f: attrs={r['episode_id']:r for r in csv.DictReader(f)}
    assert len(cohort)==31 and set(zh)==set(english)==set(cohort)
    for k in cohort:
        c=media[k]; a=attrs[c['id']]; folder=RUN/'no_rules'/k; node=RUN/'nodes'/k
        result=read(folder/'result.json'); chosen=read(node/'result.json'); sched=read(node/'scheduled.json')
        B=result['alarm_B']; nxt=next((f for f in sched['nodes'] if f>B),None)
        assert result['deviated'] and not result['baseline_success'] and B in sched['nodes'] and (nxt is not None or B==sched['terminal'])
        c.update(tag=k,ne=float(a['NE']),termination=a['termination'],label=a['label'],alarmNode=B,nextNode=nxt,
                 decision=int(a['decision_step']) if a['decision_step'] else None,confirm=int(a['confirmation_step']) if a['confirmation_step'] else None,
                 frames=[int(f) for f in a['reviewed_rgb_steps'].split()],rawCount=len(chosen['candidates']))
        trans=iter(english[k])
        for field in ('expected','actual','reason'):
            c[field]=[a[field],next(trans)] if a[field] else ['—','—']
        assert next(trans,None) is None
        c['variants']={'earlier':dict(nodes=chosen['retained'],pairs=[dict(previous=r['previous'],current=r['current'],answer=r['answer'],seconds=r['end_to_end_s']) for r in lines(node/'comparisons.jsonl')])}
        c['windows']=[dict(frames=r['frames'],selected=r['selected_frame'],answer=r['answer'],seconds=r['end_to_end_s']) for r in lines(node/'selection.jsonl')]
        instruction=read(folder/'instruction.json'); prefixes=[]; turns=[]
        for r in lines(folder/'calls.jsonl'):
            p=r['committed_progress']
            if p and (not prefixes or p!=prefixes[-1]): prefixes.append(p)
            assert instruction.startswith(p) and r['answer']==('OFF_ROUTE' if r['deviated'] else 'ON_ROUTE\n'+p)
            turns.append(dict(start=r['A'],node=r['B'],terminal=r['terminal'],available=r['available_at'],
                              frames=[i['frame'] for i in r['images']],seconds=r['end_to_end_s'],deviated=r['deviated'],
                              answer=r['answer'],text=[''.join(zh[k][:len(prefixes)]),p]))
        assert len(zh[k])==len(prefixes)+int(not prefixes or prefixes[-1]!=instruction),(k,len(zh[k]),prefixes)
        c['instruction']=[''.join(zh[k]),instruction];cases.append(c);progress[k]=turns
    def inject(start,end,payload):
        nonlocal page
        i=page.index(start)+len(start);j=page.index(end,i);page=page[:i]+payload+page[j:]
    def rep(old,new):
        nonlocal page
        assert old in page,old
        page=page.replace(old,new)
    inject('const CASES=',';</script>',compact(cases))
    inject('const progressAtNodes=',';\n',compact(progress))
    prompt=next((RUN/'source').rglob('no_rules.txt')).read_text()
    pzh='你会收到原始导航指令、本段开始时已经完成的部分，以及按时间顺序排列的图像。第一张图显示本段的起点，最后一张图显示本段的终点。\n\n结合此前的进度和图像，判断机器人在这一段执行的动作是否遵循了指令的要求。\n\n如果偏航，只输出 OFF_ROUTE。\n\n如果未偏航，第一行输出 ON_ROUTE，第二行输出截至最后一张图时已完成的指令前缀。从原指令开头逐字复制到当时完成的最后一个动作。如果没有完成新的动作，原样重复此前的前缀。'
    inject('const JUDGE_PROMPT=',';\n',compact([pzh,prompt]))
    rep('RxR30 · 回退点识别','RxR200 · 无规则版报警回放');rep('RxR30 · Checkpoint detection','RxR200 · No-rules alarm replay')
    rep('显式偏航判定 · 30 条失败轨迹 · 14 条报警（4 条首段）','共同完成 149 条时 · 原版失败且无规则版报警的 31 条')
    rep('Explicit verdict · 30 failed trajectories · 14 alarms (4 on the first segment)','Snapshot of 149 paired reviews · 31 baseline failures with no-rules alarms')
    rep('const types={','const types={other:["其他失败","Other failure"],uncertain:["归因不确定","Uncertain attribution"],')
    rep('data-zh="错在哪里" data-en="Branch attribution"','data-zh="原版轨迹的离线归因" data-en="Offline baseline attribution"')
    rep('d=item.pose[item.decision]','d=item.pose[item.alarmNode]')
    page,n=re.subn(r'<label><input id="branch".*?</label>','<label><input id="showJudgeAlarm" type="checkbox" checked><i class="legend" style="background:#cb163d"></i><span data-zh="报警节点到下一有效节点" data-en="Alarm node to next retained node"></span></label>',page,count=1); assert n
    rep('<label><input id="showJudgeAlarm" type="checkbox" checked><span data-zh="在地图上显示本轮报警区间（红色）" data-en="Show this run’s alarm interval on the map (red)"></span></label>','<p id="alarmRouteInfo" class="small"></p>')
    page,n=re.subn(r'  if\(byId\("branch"\).checked\)\{.*?\n  \}\n','',page,count=1,flags=re.S); assert n
    rep('["ref","walk","branch"]','["ref","walk"]');rep(';byId("branch").checked=false','')
    rep('line(item.pose.slice(end.start,end.node+1),"#cb163d",5);','if(item.nextNode!==null)line(item.pose.slice(end.node,item.nextNode+1),"#cb163d",5);')
    rep("set('judgePrompt',JUDGE_PROMPT[lang]);","""set('judgePrompt',JUDGE_PROMPT[lang]);
  set('alarmRouteInfo',L('报警节点','Alarm node')+' F'+item.alarmNode+(item.nextNode===null?L('（终止节点，无下一段）',' (terminal node; no following segment)'):L(' → 下一有效节点 F',' → next retained node F')+item.nextNode));""")
    rep('L("箭头为当前位姿，D 为决策，C 为确认，G 为目标。底图取决策高度 ","Arrow: current pose. D: decision. C: confirmation. G: goal. Map at decision elevation ")','L("箭头为当前位姿，G 为目标。底图取报警节点高度 ","Arrow: current pose. G: goal. Map at alarm-node elevation ")')
    rep('L("放大分岔","Zoom to junction")','L("放大报警点","Zoom to alarm node")')
    rep('Math.min(c.pose.length-1,start)):0','Math.min(c.pose.length-1,start)):c.alarmNode')
    rep('progressAtNodes[initial.tag][0].node','initial.alarmNode')
    rep('set("decision",L(', 'byId("decision").hidden=item.decision===null;byId("confirm").hidden=item.confirm===null;set("decision",L(')
    rep('rxr30-keep-earlier-v1','rxr200-no-rules-alarm31-v1')
    rep('rxr30_checkpoint_notes.json','rxr200_no_rules_notes.json')
    assert '决策到确认' not in page and 'byId("branch")' not in page and page.count('id="showJudgeAlarm"')==1
    online=OUT/'online';(online/'index.html').write_text(page)
    assets=[f for c in cases for f in [c['mapImage'],*c['sheets']]]
    assert all((online/f).is_file() for f in assets)
    (online/'online_manifest.json').write_text(compact(dict(html='index.html',assets=assets)))
    with (OUT/'index.html').open('wb') as target:
        pos=0
        for match in re.finditer(r'assets/R\d{3}/(?:floor\.png|\d+\.jpg)',page):
            name=match.group();target.write(page[pos:match.start()].encode());target.write(b'data:image/'+(b'png' if name.endswith('.png') else b'jpeg')+b';base64,'+base64.b64encode((online/name).read_bytes()));pos=match.end()
        target.write(page[pos:].encode())
    print('cases',len(cases),'terminal',sum(c['nextNode'] is None for c in cases),'assets',len(assets),flush=True)

if __name__=='__main__':main()
