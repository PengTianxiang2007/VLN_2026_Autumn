"""Populate the published R007 layout with the two historical batches."""
import base64
import csv
import hashlib
import json
import re
from pathlib import Path

from media import BATCHES, HERE, OUT, ROOT, TEMPLATE, read

def rows(p):
    return [json.loads(line) for line in p.read_text().splitlines()]

def compact(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('</','<\\/')

def translation(p):
    return {k:v.split('|') for k,v in (l.split(' ',1) for l in p.read_text().splitlines())}

def main():
    sample=read(HERE/'sample.json')
    media=read(OUT/'media.json')
    source=ROOT/'experiments'/TEMPLATE.parents[3].relative_to(ROOT/'outputs')/'exports/no_rules_alarm31_01'
    zh={**translation(source/'instruction_segments_zh.txt'),**translation(HERE/'instruction_segments_zh.txt')}
    en={**translation(source/'attribution_en.txt'),**translation(HERE/'attribution_en.txt')}
    with (ROOT/'experiments/crossing_analysis/rxr_seed2_400/run_20261123_01/attribution.csv').open(encoding='utf-8-sig') as f:
        attrs={r['episode_id']:r for r in csv.DictReader(f)}
    scoring=Path(read(BATCHES/sample['cases'][0]['source']/'plan.json')['scoring_source'])
    scores={str(r['episode_id']):r for r in rows(scoring)}
    cases=[]
    progress={}
    for r in sample['cases']:
        k=r['case']
        c=media[k]
        run=BATCHES/r['source']
        node=run/'nodes'/k
        folder=run/'no_rules'/k
        result=read(folder/'result.json')
        chosen=read(node/'result.json')
        schedule=read(node/'scheduled.json')
        b=result['alarm_B']
        nxt=next((f for f in schedule['nodes'] if f>b),None)
        assert result['deviated'] and b in schedule['nodes'] and (nxt is not None or b==schedule['terminal'])
        sc=scores[c['id']]
        ok=bool(sc['success'])
        assert ok==r['baseline_success'] and sc['spl']==r['baseline_spl'] and c['id']==str(result['episode_id'])
        a=attrs.get(c['id'],{})
        assert ok or a,k
        c.update(ne=sc['ne'],baselineSuccess=ok,spl=sc['spl'],alarmNode=b,nextNode=nxt,
                 label=a.get('label') or 'success',termination=a.get('termination') or ('STOP' if c['pose'][-1][4]==0 else 'limit'),
                 decision=int(a['decision_step']) if a.get('decision_step') else None,
                 confirm=int(a['confirmation_step']) if a.get('confirmation_step') else None,
                 frames=list(map(int,a.get('reviewed_rgb_steps','').split())),rawCount=len(chosen['candidates']))
        english=iter(en.get(k,[]))
        for field in ('expected','actual','reason'):
            c[field]=[a[field],next(english)] if a.get(field) else ['—','—']
        assert next(english,None) is None
        if ok:
            c['reason']=['原版导航正式评分为成功。此任务没有历史失败归因。','The original navigation run was scored as successful. There is no historical failure attribution for this episode.']
        c['variants']={'earlier':dict(nodes=chosen['retained'],pairs=[dict(previous=t['previous'],current=t['current'],answer=t['answer'],seconds=t['end_to_end_s']) for t in rows(node/'comparisons.jsonl')])}
        c['windows']=[dict(frames=t['frames'],selected=t['selected_frame'],answer=t['answer'],seconds=t['end_to_end_s']) for t in rows(node/'selection.jsonl')]
        instruction=read(folder/'instruction.json')
        turns=[]
        prefixes=[]
        for t in rows(folder/'calls.jsonl'):
            p=t['committed_progress']
            assert instruction.startswith(p) and t['answer']==('OFF_ROUTE' if t['deviated'] else 'ON_ROUTE\n'+p),(k,t['answer'])
            if p and (not prefixes or p!=prefixes[-1]):
                assert not prefixes or p.startswith(prefixes[-1])
                prefixes.append(p)
            turns.append(dict(start=t['A'],node=t['B'],terminal=t['terminal'],available=t['available_at'],
                              frames=[x['frame'] for x in t['images']],seconds=t['end_to_end_s'],deviated=t['deviated'],
                              answer=t['answer'],text=[''.join(zh[k][:len(prefixes)]),p]))
        assert len(zh[k])==len(prefixes)+int(not prefixes or prefixes[-1]!=instruction),(k,prefixes)
        assert turns[-1]['deviated'] and turns[-1]['node']==b and turns[-1]['start']==r['alarm_A']
        c['instruction']=[''.join(zh[k]),instruction]
        progress[k]=turns
        cases.append(c)
    page=TEMPLATE.read_text()
    for name,data in [('const CASES=',cases),('const progressAtNodes=',progress)]:
        i=page.index(name)+len(name)
        _,n=json.JSONDecoder().raw_decode(page[i:])
        page=page[:i]+compact(data)+page[i+n:]
    for old,new in [
        ('RxR200','RxR380'),('共同完成 149 条时 · 原版失败且无规则版报警的 31 条','380 条中有 114 条报警 · 随机抽取 20 条 · 原版成功 3 条、失败 17 条'),
        ('Snapshot of 149 paired reviews · 31 baseline failures with no-rules alarms','114 alarms in 380 episodes · 20 sampled · 3 original successes and 17 failures'),
        ('const types={','const types={success:["原版成功","Original success"],'),
        ('+types[c.label][lang]+','+(c.baselineSuccess?L("原版成功","Original success"):L("原版失败","Original failure"))+'),
        ('+termination+" · NE "','+termination+" · SR "+Number(item.baselineSuccess)+" · SPL "+item.spl.toFixed(3)+" · NE "'),
        ('rxr200-no-rules-alarm31-v1','rxr380-no-rules-alarm20-v1'),('rxr200_no_rules_notes.json','rxr380_no_rules_notes.json')]:
        assert old in page,old
        page=page.replace(old,new)
    assert '../rxr200' not in page and '决策到确认' not in page
    online=OUT/'online'
    (online/'index.html').write_text(page)
    assets=[f for c in cases for f in [c['mapImage'],*c['sheets']]]
    assert len(set(assets))==len(assets) and all((online/f).is_file() for f in assets)
    (online/'online_manifest.json').write_text(compact(dict(html='index.html',assets=assets)))
    # Restore the full-resolution renderer for the self-contained offline edition.
    offline=page.replace('ctx.drawImage(im,(s%3)*320,Math.floor(s/3)*240,320,240','ctx.drawImage(im,(s%3)*640,Math.floor(s/3)*480,640,480')
    assert offline!=page
    with (OUT/'index.html').open('wb') as output:
        i=0
        for m in re.finditer(r'assets/(R\d{3})/(floor\.png|\d+\.webp)',offline):
            output.write(offline[i:m.start()].encode())
            path=(online/m.group() if m[2]=='floor.png' else OUT/'offline_assets'/m[1]/Path(m[2]).with_suffix('.jpg'))
            mime='png' if m[2]=='floor.png' else 'jpeg'
            output.write(('data:image/'+mime+';base64,').encode()+base64.b64encode(path.read_bytes()))
            i=m.end()
        output.write(offline[i:].encode())
    summary=dict(cases=len(cases),success=sum(c['baselineSuccess'] for c in cases),mean_spl=sum(c['spl'] for c in cases)/len(cases),
                 frames=sum(len(c['pose']) for c in cases),terminal=sum(c['nextNode'] is None for c in cases),
                 files=len(assets)+1,bytes=sum((online/p).stat().st_size for p in ['index.html',*assets]),
                 html_sha256=hashlib.sha256((online/'index.html').read_bytes()).hexdigest(),
                 template_sha256=hashlib.sha256(TEMPLATE.read_bytes()).hexdigest())
    (HERE/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(summary)

if __name__=='__main__':
    main()
