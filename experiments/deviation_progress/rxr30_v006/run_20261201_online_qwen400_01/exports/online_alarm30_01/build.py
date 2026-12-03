"""Use the 380-case replay layout with the online episode's own frames and events."""
import base64
import hashlib
import json
import math
import re
from pathlib import Path

from media import BATCHES, HERE, OUT, ROOT, TEMPLATE, read


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def segments(lang):
    return {key:text.split('|') for key,text in (l.split(' ',1) for l in (HERE/f'instruction_segments_{lang}.txt').read_text().splitlines())}


def histories(sample):
    media=read(OUT/'media.json')
    en,zh=segments('en'),segments('zh')
    original={}
    scoring_source=Path(read(BATCHES/'run_20261201_mixed200_action_rules_pair_01/plan.json')['scoring_source'])
    for path in (scoring_source, ROOT/'outputs/reproduction/streamvln_rxr/run_20261201_rgb300_gpu1_01/result.json'):
        for r in lines(path):
            if all(math.isfinite(r[k]) for k in ('success','spl','os','ne','ndtw')):
                original.setdefault(str(r['episode_id']),r)
    cases,progress=[],{}
    for r in sample['cases']:
        k=r['case']; c=media[k]
        folder=BATCHES/r['source']/'online'/r['capture']
        result=read(folder/'qwen_supervision/result.json')
        ev=lines(folder/'qwen_supervision/events.jsonl')
        select=[x for x in ev if x['kind']=='selection']
        dedup=[x for x in ev if x['kind']=='dedup']
        terminal=r['terminal']
        b=r['alarm_B']
        nodes=result['nodes']
        assert r['received']==result['first_alarm']['robot_frame'] and b in nodes and nodes[-1]==terminal
        assert [f for w in select for f in w['frames']]==list(range(terminal+1))
        assert len(en[k])==len(zh[k]) and ''.join(en[k])==read(folder/'episode.json')['instruction'].strip()
        prefixes={'':''}; eng='';ch=''
        for a,z in zip(en[k],zh[k]):
            assert z.strip()
            eng+=a;ch+=z;prefixes[eng]=ch
        turns=[]
        for t in (x for x in ev if x['kind']=='verdict'):
            p=t['committed_progress']
            assert t['answer'].strip()==('OFF_ROUTE' if t['deviated'] else ('ON_ROUTE\n'+p).strip())
            turns.append(dict(start=t['A'],node=t['B'],available=t['robot_frame'],terminal=t['B']==terminal,
                              frames=[i['frame'] for i in t['images']],seconds=t['end_to_end_s'],deviated=t['deviated'],
                              answer=t['answer'],text=[prefixes[p],p]))
        assert turns[-1]['deviated'] and (turns[-1]['start'],turns[-1]['node'],turns[-1]['available'])==(r['alarm_A'],b,r['received'])
        decisions=[dict(frames=t['frames'],selected=t['candidate'],answer=t['answer'],seconds=t['end_to_end_s'],available=t['robot_frame']) for t in select]
        pairs=[dict(previous=t['previous'],current=t['current'],answer=t['answer'],seconds=t['end_to_end_s'],available=t['robot_frame']) for t in dedup]
        known={t['candidate']:t['robot_frame'] for t in select if t['candidate'] is not None}
        known.update({p['current']:p['available'] for p in pairs})
        kept=[dict(node=n,at=known[n]) for n in result['retained']]
        if terminal not in result['retained']:kept.append(dict(node=terminal,at=terminal))
        score=original.get(r['episode_id'])
        baseline=int(score['success']) if score else None
        paired=(f"SR {baseline} · SPL {score['spl']:.3f}" if score else '')
        c.update(instruction=[ch,eng],ne=r['ne'],navSuccess=r['score'],spl=r['spl'],baselineSuccess=baseline,
                 termination='STOP' if c['pose'][-1][4]==0 else 'limit',alarmNode=b,received=r['received'],
                 nextNode=next((n for n in nodes if n>b),None),decision=b,confirm=r['received'],frames=turns[-1]['frames'],
                 expected=[f"F{r['alarm_A']} → F{b}"]*2,actual=[f"F{r['received']}"]*2,
                 reason=([paired]*2 if score else ['没有同 seed 的配对成绩','No matched score for this seed']),
                 rawCount=sum(w['selected'] is not None for w in decisions),windows=decisions,known=kept,
                 variants={'earlier':dict(nodes=nodes,pairs=pairs)})
        cases.append(c);progress[k]=turns
    return cases,progress


def main():
    sample=read(HERE/'sample.json')
    cases,progress=histories(sample)
    page=TEMPLATE.read_text()
    def get(name):
        start=page.index(name)+len(name)
        val,end=json.JSONDecoder().raw_decode(page[start:])
        return start,end,val
    def inject(name,data):
        nonlocal page
        i,n,_=get(name)
        raw=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('</','<\\/')
        page=page[:i]+raw+page[i+n:]
    def replace(old,new):
        nonlocal page
        assert old in page,old
        page=page.replace(old,new)
    def region(start,end,body):
        nonlocal page
        i=page.index(start);j=page.index(end,i)
        page=page[:i]+body+page[j:]
    inject('const CASES=',cases)
    inject('const progressAtNodes=',progress)
    frozen=BATCHES/'run_20261201_online_qwen50_timing_01'
    for actual,pair in zip(('select','dedup','verdict'),[*get('const PROMPTS=')[2],get('const JUDGE_PROMPT=')[2]]):
        assert pair[1].strip()==(frozen/(actual+'.txt')).read_text().strip(),actual
    replace('RxR380','RxR500')
    replace('无规则版报警回放','在线偏航报警回放')
    replace('No-rules alarm replay','Online deviation alarm replay')
    replace('380 条中有 114 条报警 · 随机抽取 20 条 · 原版成功 3 条、失败 17 条','500 条中有 132 条报警 · 随机抽取 30 条 · 导航成功 15 条、失败 15 条')
    replace('114 alarms in 380 episodes · 20 sampled · 3 original successes and 17 failures','132 alarms in 500 episodes · 30 sampled · 15 navigation successes and 15 failures')
    replace('rxr380-no-rules-alarm20-v1','rxr500-online-alarm30-v1')
    replace('rxr380_no_rules_notes.json','rxr500_online_alarm30_notes.json')
    replace('Number(item.baselineSuccess)','item.navSuccess')
    replace('const types={', '''const navLabel=c=>c.navSuccess?L("在线成功","Online success"):L("在线失败","Online failure");
const baselineLabel=c=>c.baselineSuccess===null?L("原版无配对","Original unpaired"):c.baselineSuccess?L("原版成功","Original success"):L("原版失败","Original failure");
const types={''')
    replace('(c.baselineSuccess?L("原版成功","Original success"):L("原版失败","Original failure"))','(navLabel(c)+" · "+baselineLabel(c))')
    replace('types[item.label][lang]','navLabel(item)')
    for old,new in [
        ('原版轨迹的离线归因','本次在线报警'),('Offline baseline attribution','Online alarm details'),
        ('data-zh="应走" data-en="Expected"','data-zh="评审区间" data-en="Reviewed interval"'),
        ('data-zh="实走" data-en="Actual"','data-zh="结果返回时的机器人帧" data-en="Robot frame at receipt"'),
        ('data-zh="判据" data-en="Evidence"','data-zh="同任务原版成绩" data-en="Matched original score"'),
        ('每步画面取自同一次导航的原始 RGB 记录。决策步和确认步来自离线归因。','每一步的画面与位姿来自本次在线导航。报警节点和结果返回帧取自同一次 Qwen 调用。'),
        ('Every frame comes from the original RGB recording of this run. Decision and confirmation steps come from the offline review.','RGB and poses come from this online run. The alarm node and receipt frame come from the same Qwen call.'),
        ('L("决策步 ","Decision ")','L("报警节点 F","Alarm node F")'),('L("确认步 ","Confirmation ")','L("返回帧 F","Receipt F")'),
        ("L('首次报警帧','First alarm')","L('首次报警节点','First alarm node')"),
        ('<span id="alarmRange"></span>','<span id="alarmRange"></span><button id="receiptJump"></button>'),
        ('const alarm=rows.at(-1);',"""const alarm=rows.at(-1);
  set('receiptJump',L('结果返回时机器人在 F','Robot at receipt: F')+alarm.available);
  byId('receiptJump').onclick=()=>jump(alarm.available);"""),
        ("if(end.deviated)marker",'''if(item.received!==end.node)marker(item.pose[item.received],L("返回 F","Receipt F")+item.received,"#995200",-45);
  if(end.deviated)marker'''),
        ("L('窗口结束时输出','Output at window end')","(L('选点结果返回于 F','Selection returned at F')+w.available+' ·')"),
        ("+' · '+pair.seconds.toFixed(2)+' s'","+' · '+pair.seconds.toFixed(2)+' s · '+L('返回于 F','Returned at F')+pair.available"),
    ]: replace(old,new)
    replace("latest.deviated?L('偏航','Off route'):L('未偏航','On route'),","latest.available>step?L('等待本段结果','Awaiting segment verdict'):latest.deviated?L('偏航','Off route'):L('未偏航','On route'),")
    replace('本段模型回答与输入帧','本段模型最终回答与输入帧')
    replace('Model response and input frames','Eventual model response and input frames')
    region('  const decided=item.windows.filter' ,'  const modelAnswer=',"  const known=item.known.filter(x=>x.at<=step).map(x=>x.node);\n")
    replace("const latest=rows.filter(r=>r.node<=step).at(-1);","const latest=rows.filter(r=>r.node<=step).at(-1);\n  const received=rows.filter(r=>r.available<=step).at(-1);")
    replace("latest?.deviated && step>latest.node","latest?.deviated && step>latest.available")
    region("  set('progressText',latest?", "  byId('resultBox')", """  const prefix=received?.text[lang]||L('尚未确认完成任何指令。','No instruction steps confirmed yet.');
  set('progressText',prefix+(latest && latest.available>step?L('（本段判断将在 F',' (This verdict returns at F')+latest.available+L(' 返回。）',').'):''));
""")
    assets=[path for c in cases for path in [c['mapImage'],*c['sheets']]]
    online=OUT/'online'
    assert len(assets)==len(set(assets)) and all((online/p).is_file() for p in assets)
    (online/'index.html').write_text(page)
    (online/'online_manifest.json').write_text(json.dumps(dict(html='index.html',assets=assets)))
    offline=page.replace('ctx.drawImage(im,(s%3)*320,Math.floor(s/3)*240,320,240','ctx.drawImage(im,(s%3)*640,Math.floor(s/3)*480,640,480')
    assert page!=offline
    with (OUT/'index.html').open('wb') as out:
        pos=0
        for m in re.finditer(r'assets/(R\d{3})/(floor\.png|\d+\.webp)',offline):
            out.write(offline[pos:m.start()].encode())
            path=(online/m.group() if m[2]=='floor.png' else OUT/'offline_assets'/m[1]/Path(m[2]).with_suffix('.jpg'))
            out.write((b'data:image/png;base64,' if m[2]=='floor.png' else b'data:image/jpeg;base64,')+base64.b64encode(path.read_bytes()))
            pos=m.end()
        out.write(offline[pos:].encode())
    summary=dict(cases=len(cases),success=sum(c['navSuccess'] for c in cases),frames=sum(len(c['pose']) for c in cases),
                 terminal=sum(c['nextNode'] is None for c in cases),delayed=sum(c['received']>c['alarmNode'] for c in cases),
                 files=1+len(assets),bytes=sum((online/p).stat().st_size for p in ['index.html',*assets]),
                 template_sha256=hashlib.sha256(TEMPLATE.read_bytes()).hexdigest(),html_sha256=hashlib.sha256(page.encode()).hexdigest())
    (HERE/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(summary)

if __name__=='__main__':
    main()
