"""Offline review against independently read frames. No model or navigation calls."""
import csv,json,sys,statistics as st
from pathlib import Path
from collections import Counter
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
FOLDER={
 'original': OUT.with_name('run_20261227_qwen4_gguf_01')/'fixed10',
 'T': OUT.with_name('run_20261228_qwen4_forkst500_01')/'full/T',
 'no_forks': OUT.with_name('run_20261228_qwen4_noforks500_01')/'full/no_forks',
}
def load(p):return json.loads(p.read_bytes())
def table(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def write(p,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
def inside(t,span):
    return any(int(part.split('-')[0])<=t<=int(part.split('-')[1]) for part in span.split('/'))
def judge(at,r):
    for i,span in enumerate(r['clear'].split(),1):
        if inside(at,span):return str(i)
    if any(inside(at,s) for s in r['uncertain'].split()):return '?'
    return 'x'
def timeline(x):
    m=x['memory']
    return m.get('spatiotemporal',m.get('temporal'))
def run(phase):
    ref={r['tag']:r for r in table(HERE/'dev_review.csv')}
    assert set(ref)==set(load(HERE/'split.json')['dev'])
    labels={r['tag']:r for r in table(HERE.with_name('run_20261228_qwen4_forkst500_01')/'full/paired.csv') if r['variant']=='T' and r['tag'] in ref}
    assert set(ref)==set(labels)
    groups=FOLDER if phase=='control' else {v:OUT/phase/v for v in load(HERE/phase/'summary.json') if v!='original'}
    lines=[];detail=[]
    target=HERE/phase
    target.mkdir(exist_ok=True)
    for v,path in groups.items():
        counts=Counter()
        for k,r in ref.items():
            task=path/k
            x=load(task/'result.json')
            rows=timeline(x)
            seen=set()
            marks=sorted({f['at'] for w in rows for f in w.get('forks',[])})
            counts['stored_tasks']+=bool(marks)
            counts['records']+=len(marks)
            for at in marks:
                metric=judge(at,r)
                if metric=='?':cat='uncertain'
                elif metric=='x':cat='wrong'
                elif metric in seen:cat='repeat'
                else:
                    cat='confirmed'
                    seen.add(metric)
                counts[cat]+=1
                detail.append(dict(variant=v,tag=k,at=at,outcome=cat,event=metric))
            counts['confirmed_tasks']+=bool(seen)
            counts['events']+=len(r['clear'].split())
            counts['alarm_fp' if int(labels[k]['success']) else 'alarm_tp']+=bool(x['first'])
            counts['early_fp' if int(labels[k]['success']) else 'early_tp']+=bool(x['early'])
            for i in range(x['calls']):
                c=load(task/f'call-{i:04d}.json')
                if c['input']['kind'] not in ('initial','segment'): continue
                counts['windows']+=1
                counts['tokens']+=c['tokens']
                counts['prompt_tokens']+=c['prompt_tokens']
                if phase!='control':
                    if c['input']['kind']=='segment':assert set(c['input']['data']['prior'])=={'last_fact','proof'}
                    assert all(set(f)=={'at'} for f in c['answer']['forks'])
                    counts['rejected']+=sum(f['at'] not in c['input']['frames'] for f in c['answer']['forks'])
        n=counts['windows']
        row=dict(variant=v,**{k:counts[k] for k in ['stored_tasks','records','confirmed_tasks','confirmed','events','repeat','wrong','uncertain','alarm_tp','alarm_fp','early_tp','early_fp','rejected']},out=round(counts['tokens']/n,2),inp=round(counts['prompt_tokens']/n,2))
        lines.append(row)
    write(target/'quality.csv',lines)
    if detail:write(target/'review.csv',detail)
    print('n,success,spl',len(ref),sum(int(x['success']) for x in labels.values()),st.mean(float(x['spl']) for x in labels.values()))
    print((target/'quality.csv').read_text())
if __name__=='__main__':run(sys.argv[1])
