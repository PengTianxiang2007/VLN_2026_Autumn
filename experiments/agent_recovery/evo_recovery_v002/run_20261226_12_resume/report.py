"""Policy audit, paired costs and transfer scores. Do not unblind partial test groups."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
import os
import sys
import tarfile
from statistics import mean
from run import STAGES,groups,path,checkpoint,read,HERE,ROOT,OUT
from core.evo_resume.choice import choose,fixed,evidence,update,feedback
from core.evo_continuation.episode import hash_json
sys.path.insert(0,str(HERE.parent))
from paired import describe,compact,compare,dump,table

R2=OUT.parent.parent/'evo_recovery_v001/run_20261218_native_repeat_01/round2'
DEV=OUT.parent/'run_20261226_05_transfer'
ASSET=ROOT.parents[2]/'resources/assets/StreamVLN'
LABELS=['native','online','clear','retrace','history','fixed','terminal','local']


def load():
    blocks=groups()
    bank={}
    dev=[]
    data=[]
    controls=None
    for k,ids in enumerate(blocks):
        ready=[e for e in ids if (path(k,e)/'scored.json').is_file()]
        if k>=2 and len(ready)<len(ids):
            print(STAGES[k],'locked',len(ready),'of',len(ids))
            continue
        if not ready:break
        assert read(checkpoint(k))==bank
        rows=[(path(k,e),read(path(k,e)/'scored.json')) for e in ready]
        for (f,s),eid in zip(rows,ready):
            assert (s['eid'],s['block'],s['policy_digest'])==(eid,STAGES[k],hash_json(bank))
            if s['context']:
                assert s['choice']==choose(bank,s['context'],s['available'])
            else:assert s['choice']=='A'
        data.extend(rows)
        if k<2:
            if len(ready)<len(ids):break
            dev.extend(s for f,s in rows)
            pairs=[evidence(s) for f,s in rows if s['context']]
            bank=update(bank,pairs)
            if not checkpoint(k+1).is_file():break
            assert bank==read(checkpoint(k+1))
            if k==1:
                controls=read(OUT/'controls.json')
                all_ev=[evidence(s) for s in dev if s['context']]
                assert controls['policy']==hash_json(bank)
                assert controls['dev']==[s['eid'] for s in dev] and controls['fixed']==fixed(all_ev)
                assert all(controls[a]==update({},all_ev,a) for a in ('local','terminal'))
    return data,controls


def predictions(s,ctrl):
    if s['context'] is None:return {k:'A' for k in LABELS[:(None if ctrl else 5)]}
    opts=s['available']
    fallback=lambda a:a if a in opts else 'D'
    choices=dict(native='A',online=s['choice'],clear='D',retrace=fallback('P'),history=fallback('H'))
    if ctrl:
        choices['fixed']=fallback(ctrl['fixed'])
        for v in ('terminal','local'):choices[v]=choose(ctrl[v],s['context'],opts)
    return choices


def previous(s):
    e=s['eid']
    if s['block']=='open':
        file=R2/f'episode-{e}/events.jsonl'
        return ''.join(q['executed'][0].upper() for q in map(json.loads,file.read_bytes().splitlines())
                       if q['kind']=='observation' and q['frame'])
    if s['block'] in STAGES[:2]:
        f=DEV/s['block']/f'episode-{e}/scored.json'
        if f.is_file():return read(f)['outcomes']['A']['actions']


def audit(folder,s):
    def validate(events,records,sequence):
        prompts=[v for v in events if v['kind']=='inference']
        assert len(prompts)==len(records)
        for i,(v,q) in enumerate(zip(prompts,records)):
            t=q['t']
            scores=[x['score'] for x in records[max(0,i-2):i+1]]
            assert abs(q['risk']-sum(scores)/len(scores))<1e-6
            assert q['alarm']==(q['risk']>2.54) and v['answer']==q
            assert v['frame']==t==max(v['frames']) and 0<=min(v['frames']) and len(v['frames'])<=9
            assert set(v['data'])=={'recent','plan'} and 0 not in q['proposal']
            assert ''.join('SFLR'[x] for x in v['data']['recent'])==sequence[max(0,t-12):t]
            assert v['data']['plan']==q['proposal']
        return len(prompts)
    def actual(events):
        return ''.join(v['executed'][0].upper() for v in events if v['kind']=='observation' and v['frame'])
    with tarfile.open(folder/s['archive'],'r:') as arc:
        stream=lambda k:[json.loads(line) for line in arc.extractfile(k)]
        main=stream('events.jsonl')
        assert actual(main)==s['prefix_actions']
        assert sum(v['kind']=='proposal' and v['plan']['generated'] for v in main)==s['calls']+bool(s['context'])
        validate(main,s['checks'],s['prefix_actions'])
        if s['context']:
            lock=json.load(arc.extractfile('lock.json'))
            assert all(s[k]==v for k,v in lock.items())
            for arm,r in s['outcomes'].items():
                branch=stream(arm+'/events.jsonl')
                assert s['prefix_actions']+actual(branch)==r['actions']
                assert sum(v.get('actor')=='external' for v in branch if v['kind']=='observation')==r['moves']
                validate(branch,r['checks'],r['actions'])


def row(folder,s,ctrl,task,full):
    eid=s['eid']
    assert s['seed']==100 and s['instruction']==task['instruction']['instruction_text']
    arms=s['outcomes']
    selected=s['choice']
    assert list(arms)==s['available'] or set(arms)==set(s['available'])
    assert list(arms)[0]==selected and s['steps']==len(s['prefix_actions'])
    ctx=s['context']
    assert sum(q['alarm'] for q in s['checks'])==int(bool(ctx))
    if ctx:
        assert s['checks'][-1]['t']==s['steps']
        assert ctx==('same' if s['pending'][0]==s['probe'][0] else 'changed')
        assert s['probe']==arms['D']['initial'] and s['pending']==arms['A']['initial']
    q=arms[selected]
    donor=previous(s)
    out=dict(eid=eid,seed=100,scene=q['scene'],block=s['block'],choice=selected,context=ctx,alarm=int(bool(ctx)),
             at=s['steps'] if ctx else None,probe=''.join(x[0].upper() for x in s.get('probe',[])),
             pending=''.join(x[0].upper() for x in s.get('pending',[])),
             anchor=(s['anchor'] or {}).get('frame'),possible=int('P' in arms),takeovers=int(selected!='A'),
             change=int(bool(ctx) and selected!='D'),moves=q['moves'],handback=q['handback'],steps=q['steps'],
             feedback=q['feedback'],monitor=len(s['checks']),verify=len(q['checks']),
             all_checks=len(s['checks'])+sum(len(v['checks']) for v in arms.values()),
             calls=s['calls']+int(bool(ctx))+q['extra_calls'],monitor_s=s['monitor_seconds'],
             takeover_seconds=s.get('decision_seconds',0.)+q['elapsed']-q['verify_seconds'] if selected!='A' else None,
             experiment_seconds=s['experiment_seconds'],n_arms=len(arms),matched_previous=int(donor==arms['A']['actions'])
             if donor is not None else None,retries=len(list(folder.glob('failure-*.json'))),
             sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None)
    for key,arm in predictions(s,ctrl).items():
        out[key]=arms[arm]['success']
        out[key+'_spl']=arms[arm]['spl']
        out[key+'_moves']=arms[arm]['moves']
        out[key+'_arm']=arm
    for arm,v in arms.items():
        assert (v['episode_id'],v['scene'])==(eid,q['scene'])
        assert v['actions'].startswith(s['prefix_actions']) and len(v['actions'])==v['steps']<=500
        if not ctx:continue
        assert v['handback']==s['steps']+v['moves'] and len(v['checks'])<=4
        assert all(v['handback']<c['t']<=v['handback']+16 for c in v['checks'])
        assert v['feedback']==feedback([c['score'] for c in v['checks']],v['translated'],2.54)
        out[arm]=v['success']
        out[arm+'_spl']=v['spl']
        out[arm+'_first']=''.join(a[0].upper() for a in v['initial'])
        out[arm+'_feedback']=v['feedback']
    if 'H' in arms:
        p,h=arms['P'],arms['H']
        assert h['actions'][:h['handback']]==p['actions'][:p['handback']] and h['gap']==p['gap']
        out['gap']=p['gap']
        out['warm']=int(bool(h['slots']))
    if full:audit(folder,s)
    return out


def summary(rows):
    if not rows:return dict(n=0)
    info=dict(n=len(rows),choices=Counter(q['choice'] for q in rows),
              contexts=Counter(q['context'] for q in rows if q['context']))
    for label in LABELS:
        if label not in rows[0]:continue
        info[label]=describe(rows,label)
        if label!='online':info['vs_'+label]=compare(rows,label,'online',ci=label in ('native','clear','fixed'))
    active=[q for q in rows if q['alarm']]
    eligible=[q for q in rows if q['possible']]
    info.update(clear_vs_native=compare(rows,'native','clear'),history_vs_clear=compare(eligible,'D','H'),
                compare_same_motion=compare(eligible,'P','H',ci=True),
                corrected=compare([q for q in rows if q['moves']>0],'native','online'),
                changed=compare([q for q in rows if q['change']],'clear','online'),
                alert_group=compare(active,'native','online'),visual_pass=sum(q.get('warm',0) for q in rows),
                previous_matches=sum(q['matched_previous']==1 for q in rows),
                previous_total=sum(q['matched_previous'] is not None for q in rows))
    for key in ('alarm','takeovers','moves','change','possible','monitor','verify','all_checks','calls',
                'monitor_s','steps','experiment_seconds','n_arms','retries'):
        info[key]=dict(total=sum(q[key] for q in rows),mean=mean(q[key] for q in rows))
    return info


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--trace',action='store_true')
    args=p.parse_args()
    items,ctrl=load()
    if not items:return
    tasks={str(t['episode_id']):t for t in json.load(gzip.open(ASSET/'r2r/val_unseen/val_unseen.json.gz'))['episodes']}
    full=len(items)==297
    with ThreadPoolExecutor(4) as pool:
        data=list(pool.map(lambda item:row(*item,ctrl,tasks[item[1]['eid']],full or args.trace),items))
    info={}
    for name in (*STAGES,'development'):
        rs=[r for r in data if r['block']==name or (name=='development' and r['block'] in STAGES[:2])]
        if not rs:continue
        v=summary(rs)
        info[name]=v
        print(name,*(a+' '+compact(v[a]) for a in LABELS if a in v),v['choices'])
    dest=HERE if full else OUT
    table(dest/'paired.csv',data)
    dump(dest/'summary.json',info)


if __name__=='__main__':main()
