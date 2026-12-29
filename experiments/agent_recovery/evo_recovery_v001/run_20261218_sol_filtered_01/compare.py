"""Offline paired development readout. No access to unselected episodes or test results."""
import hashlib
import json
import re
from statistics import mean, median
import sys
from metrics import OUT, SCREEN, read, stats, write_table

def common_end(original,edit):
    """Count unchanged trailing words. Punctuation and case alone do not count."""
    n=0
    for a,b in zip(reversed(re.findall(r"\w+",original.casefold())),
                   reversed(re.findall(r"\w+",edit.casefold()))):
        if a!=b:
            break
        n+=1
    return n

def initial_reviews(folder):
    """Read only M192 decisions up to and including the first alarm, before Sol acts."""
    reports=[]
    trigger='none'
    with (folder/'events.jsonl').open() as stream:
        for line in stream:
            row=json.loads(line)
            if row['kind']!='review':
                continue
            row.pop('seconds',None)
            reports.append(row)
            if row['alarm']:
                trigger=f"{row['end']}-"+('stop' if row['stop'] else 'route')
                break
    return trigger,hashlib.sha256(json.dumps(reports,sort_keys=True).encode()).hexdigest()

def episodes(version):
    base=OUT/version
    scored={}
    for file in base.glob('batch-*/episode-*/paired_native.json'):
        r=read(file)
        i=r['episode']
        assert i not in scored
        result=read(file.parent/'result.json')
        d=result['decisions']
        alert,reviews=initial_reviews(file.parent)
        assert (alert!='none')==bool(d)
        if d:
            assert int(alert.split('-')[0])==d[0]['effective_at']
        edits=[t['expert_input']['instruction'] for t in d if t.get('handoff_option')=='C']
        words=[len(line.split()) for line in edits]
        suffixes=[common_end(result['instruction'],line) for line in edits]
        forward=sum(m['action']=='forward' for t in d for m in t['moves'])
        scored[i]=dict(**r,edits=words,retained_tail=suffixes,first_alarm=alert,m192_reviews=reviews,external_forward=forward,
                       external_turns=r['external']-forward,native_calls=result['native_calls'],
                       total_expert_calls=result['native_calls']+r['probes'])
    return scored

def compare(versions,stage,output):
    order=(SCREEN/(stage+'.txt')).read_text().split()
    data={v:episodes(v) for v in versions}
    ids=[i for i in order if all(i in d for d in data.values())]
    if not ids:
        raise ValueError('No common scored episodes')
    summary=[]
    parts=[]
    detail=[]
    baseline=[data[versions[0]][i] for i in ids]
    sr=sum(t['before'] for t in baseline)
    spl=mean(t['base_spl'] for t in baseline)
    parts.append(f'共同评分 {len(ids)} 条。原版 R2 成功 {sr}/{len(ids)}（{sr/len(ids):.1%}），平均 SPL {spl:.4f}。')
    for name in versions:
        rows=[data[name][i] for i in ids]
        assert all((a['episode'],a['seed'],a['before'],a['base_spl']) ==
                   (b['episode'],b['seed'],b['before'],b['base_spl']) for a,b in zip(rows,baseline))
        s=stats(rows)
        codes=' '.join(r['episode'] for r in rows if r['after'])
        words=[n for r in rows for n in r['edits']]
        suffixes=[n for r in rows for n in r['retained_tail']]
        summary.append(dict(version=name,n=len(ids),success=s['Sol']['success'],sr=s['Sol']['sr'],
            spl=s['Sol']['spl'],rescued=s['rescued'],harmed=s['harmed'],alarms=s['alerts'],
            interventions=s['interventions'],moves=s['external'],probes=s['probes'],
            turns=sum(r['external_turns'] for r in rows),forward_attempts=sum(r['external_forward'] for r in rows),
            steps=sum(r['steps'] for r in rows),baseline_steps=sum(r['baseline_steps'] for r in rows),
            total_expert_calls=sum(r['total_expert_calls'] for r in rows),
            no_move_wins=sum(r['net']==1 and not r['external'] for r in rows),
            multi_intervention_wins=sum(r['net']==1 and r['interventions']>=2 for r in rows),
            median_trailing_words=median(suffixes) if suffixes else '',
            median_edit_words=median(words) if words else '',total_seconds=round(s['total_s'],1),
            mean_seconds=round(s['total_s']/len(ids),1),median_seconds=round(median(r['total_s'] for r in rows),1),
            first_alarm_changes=' '.join(r['episode'] for r,b in zip(rows,baseline) if r['first_alarm']!=b['first_alarm']),
            review_changes=' '.join(r['episode'] for r,b in zip(rows,baseline) if r['m192_reviews']!=b['m192_reviews']),
            mismatch=' '.join(s['mismatch']),successful_ids=codes))
        parts.append(f"{name} 成功 {s['Sol']['success']}/{len(ids)}（{s['Sol']['sr']:.1%}），平均 SPL {s['Sol']['spl']:.4f}，外部移动 {s['external']} 步，成功任务 {codes or '无'}。")
    for i in ids:
        ref=data[versions[0]][i]
        one=dict(episode=i,seed=ref['seed'],scene=ref['scene'],native=ref['before'],native_spl=ref['base_spl'],
                 native_steps=ref['baseline_steps'],sol_full_success=ref['sol_full_success'],
                 sol_full_spl=ref['sol_full_spl'],sol_full_steps=ref['sol_full_steps'],
                 sol_full_seconds=ref['sol_full_seconds'])
        for name in versions:
            d=data[name][i]
            one[name+'_same_reviews_as_first']=int(d['m192_reviews']==ref['m192_reviews'])
            for k in ('after','spl','prefix_match','first_alarm','decisions','interventions','external_each','external',
                      'first_control_to_score_s','probes','total_s','edits','external_forward','external_turns',
                      'native_calls','total_expert_calls','steps','retained_tail'):
                one[name+'_'+k]=d[k]
        detail.append(one)
    print('\n'.join(parts))
    write_table(OUT/(output+'_summary.csv'),summary)
    write_table(OUT/(output+'_cases.csv'),detail)

if __name__=='__main__':
    if sys.argv[1] not in ('pilot','expand','development'):
        raise SystemExit('Restricted to development data')
    compare(sys.argv[2:],sys.argv[1],sys.argv[1]+'_'+'_'.join(sys.argv[2:]))
