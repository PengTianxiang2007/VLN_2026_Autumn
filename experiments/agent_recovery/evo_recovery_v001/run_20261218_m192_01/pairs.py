"""Separate offline scoring. Never import baseline outcomes into navigation."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs/agent_recovery/evo_recovery_v001'/HERE.name
EXPERTS=('asenavln','streamvln')


def read(f):
    return json.loads(f.read_bytes())


def events(p):
    return list(map(json.loads,(p/'events.jsonl').read_text().splitlines()))


def signature(folder, frame, proposals, observed):
    h=hashlib.sha256()
    for i in range(frame+1):
        row=observed[i]
        assert row['frame']==i
        h.update(json.dumps([row[k] for k in ('actor','executed','budget')]).encode())
        h.update(hashlib.sha256((folder/row['observation_ref']).read_bytes()).digest())
        if i in proposals:
            plan=dict(proposals[i])
            plan.pop('proposal_id',None)
            h.update(json.dumps(plan,sort_keys=True).encode())
    return h.hexdigest()


def trace(ev):
    proposals={}
    observations=[]
    for row in ev:
        if row['kind']=='proposal' and row['option']=='native':
            proposals.setdefault(row['frame'],row['plan'])
        if row['kind']=='observation':
            observations.append(row)
    return proposals,observations


def paired(folder, baseline, check=True):
    r=read(folder/'result.json')
    b=read(baseline/'result.json')
    for k in ('expert','episode_id','seed','instruction','scene','budget'):
        assert r[k]==b[k],k
    assert b['mode']=='native' and r['mode']=='online'
    decisions=r['decisions']
    control=[d for d in decisions if d['option']!='A']
    first=control[0] if control else None
    cut=first['effective_at'] if first else r['steps']
    ev=events(folder)
    proposals,obs=trace(ev)
    assert r['steps']==len(obs)-1<=r['budget']
    assert len(control)==r['takeovers']
    assert sum(item['actor']=='external' for item in obs)==r['external_moves']==sum(len(d['moves']) for d in control)
    assert not any(item['executed']=='stop' for item in obs[:-1])
    assert all(e['primary_unchanged'] for e in ev if e['kind']=='selection')
    assert r['stop_reason']!='recovery_abstained'
    calls=[e for e in ev if e['kind']=='inference']
    assert len(calls)==r['model_calls']
    stop_proposals={e['end'] for e in ev if e['kind']=='review' and e['stop']}
    if obs[-1]['executed']=='stop':
        assert r['steps']-1 in stop_proposals
    matched='pending'
    if check:
        bp,bo=trace(events(baseline))
        matched=int(b['steps']>=cut and signature(baseline,cut,bp,bo)==signature(folder,cut,proposals,obs))
        if not first and matched:
            assert r['success']==b['success'] and abs(r['spl']-b['spl'])<1e-6
    return dict(expert=r['expert'],episode=r['episode_id'],scene=r['scene'],seed=r['seed'],
                version=r['version'],before=b['success'],after=r['success'],base_spl=b['spl'],spl=r['spl'],
                prefix_match=matched,prefix_end=cut,change=r['success']-b['success'],
                decisions=' '.join(str(d['effective_at'])+':'+d['option']+
                        (d['handoff_option'] if d['option']=='E' else '') for d in decisions),
                interventions=len(control),external_each=' '.join(str(len(d['moves'])) for d in control),
                external=r['external_moves'],first_control_to_score_s=round(r['seconds']-first['takeover_seconds'],3) if first else '',
                zero_moves=r['zero_move'],probes=r['probes'],steps=r['steps'],baseline_steps=b['steps'],
                requests=len(calls),reused=sum('cached' in e for e in calls),
                invalid=sum(e['job']=='invalid_response' for e in calls),
                repair_queries=sum(e['job'] in ('review','choose','move') for e in calls),
                native_s=round(b['seconds'],3),total_s=round(r['seconds'],3),
                sol_full_success='NA',sol_full_spl='NA',sol_full_steps='NA',sol_full_seconds='NA')


def summary(rows):
    def scores(k,sk):
        s=sum(x[k] for x in rows)
        return f'{s}/{len(rows)} {s/len(rows):.1%} SPL {mean(x[sk] for x in rows):.6f}'
    return dict(n=len(rows),original=scores('before','base_spl'),recovery=scores('after','spl'),
                rescued=sum(r['change']==1 for r in rows),harmed=sum(r['change']==-1 for r in rows),
                intervened=sum(r['interventions']>0 for r in rows),
                count=sum(r['interventions'] for r in rows),moves=sum(r['external'] for r in rows),
                missed=sum(r['before']==0 and not r['interventions'] for r in rows),
                mismatches=sum(r['prefix_match']==0 for r in rows),invalid=sum(r['invalid'] for r in rows))


def write(p, rows):
    with p.open('x',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def collect(runs,base,check):
    seen=set()
    for run in runs:
        for expert in EXPERTS:
            current=OUT/(run+'-'+expert)
            for path in sorted(current.glob('episode-*/result.json')):
                refs=[folder/path.parent.name for folder in
                      (OUT/(tag+'-'+expert) for tag in base.split(','))
                      if (folder/path.parent.name/'result.json').is_file()]
                if len(refs)!=1:
                    raise ValueError(f'Expected one baseline for {path}: {refs}')
                row=paired(path.parent,refs[0],check)
                k=row['episode'],row['expert'],row['seed']
                if k in seen:
                    raise ValueError(f'Duplicate case: {k}')
                seen.add(k)
                yield dict(run=run,base=refs[0].parent.name,**row)


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('runs',nargs='+')
    args.add_argument('--baseline',default='native,native-r2')
    args.add_argument('--save')
    args.add_argument('--quick',action='store_true')
    args.add_argument('--cases',action='store_true')
    opt=args.parse_args()
    rows=list(collect(opt.runs,opt.baseline,not opt.quick))
    if opt.cases:
        for r in rows:
            if r['decisions'] or r['change']:
                print(*(r[k] for k in ('expert','episode','before','after','decisions','external_each','first_control_to_score_s')))
    for e in (*EXPERTS,'all'):
        sub=[r for r in rows if e=='all' or r['expert']==e]
        if sub:
            print(e,summary(sub))
    if opt.save:
        assert not opt.quick
        write(HERE/(opt.save+'.csv'),rows)
