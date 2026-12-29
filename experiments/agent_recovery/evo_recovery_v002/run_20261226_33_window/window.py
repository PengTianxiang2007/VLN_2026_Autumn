"""Compare earlier, causal alarms on a common pre-intervention history. No new expert completions."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
from statistics import median,mean
import math
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
PRIOR=OUT.parent/'run_20261226_12_resume'
ARC=OUT.parent/'run_20261226_28_arc'
EARLY=OUT.parent/'run_20261226_04_crossed'
HOLD=OUT.parent/'run_20261226_05_transfer'
sys.path[:0]=[str(ROOT),str(HERE.parent),str(HERE.parent/HOLD.name)]
from core.evo_handoff.recovery import retrace
from core.evo_recovery import ACTIONS
from core.evo_continuation.reentry import letters
from paired import project,read,table,describe,dump,compact
from partition import write,task_list
from geometry import Walker

CLOCKS=('smooth','instant','positive')
TAU=2.54


def alarm(mode,checks):
    for k,d in enumerate(checks):
        x=mean(v['score'] for v in checks[max(0,k-2):k+1])
        assert abs(x-d['risk'])<1e-6 and d['alarm']==(x>TAU)
        if d['alarm'] or (mode!='smooth' and d['score']>TAU and (
                mode=='instant' or (k>0 and checks[k-1]['score']>0))):return k
    return None


def observe(checks,acts):
    choices={}
    for mode in CLOCKS:
        i=alarm(mode,checks)
        if i is None:
            choices[mode]=None
            continue
        t=checks[i]['t']
        assert 0<=t<=len(acts) and 'S' not in acts[:t]
        seq=[ACTIONS['SFLR'.index(z)] for z in acts[:t]]
        anchors=[]
        for rec in checks[:i]:
            b=rec['t']
            if not (0<b<t and t-b<=64 and rec['risk']<=0):continue
            reverse=letters(retrace(seq,b)).rstrip('LR')
            if 'F' in reverse and len(reverse)<=min(52,499-t):
                anchors.append({'b':b,'reverse':reverse})
        choices[mode]=dict(t=t,calls=i+1,actions=acts[:t],
              early=anchors[0] if anchors else None,recent=anchors[-1] if anchors else None)
    return choices


def records(part):
    with (HERE.parent/PRIOR.name/'partition.csv').open() as f:
        for v in csv.DictReader(f):
            stage=v['stage']
            if (stage in ('first','second'))!=(part=='dev'):continue
            score=PRIOR/stage/('episode-'+v['eid'])/'scored.json'
            yield v['eid'],'development' if part=='dev' else stage,score,None
    if part=='dev':return
    with (HERE.parent/ARC.name/'partition.csv').open() as f:
        for v in csv.DictReader(f):
            folder='episode-'+v['eid']
            score=ARC/('round'+v['block'])/folder/'scored.json'
            other=EARLY/'episodes'/folder/'native.json' if v['origin']=='04' else HOLD/'holdout'/folder/'scored.json'
            yield v['eid'],'arc',score,other


def lock(part):
    if part=='eval':
        assert (ARC/'G4.json').exists() and (OUT.parent/'run_20261226_29_arc_eval/decisions.json').exists()
    methods=[]
    for eid,block,path,source in records(part):
        s=read(path)
        assert s['seed']==100 and s['eid']==eid
        choices=observe(s['checks'],s['prefix_actions'])
        assert bool(choices['smooth'])==bool(s.get('alarm',s.get('context')))
        if choices['smooth']:
            assert choices['smooth']['t']==len(s['prefix_actions'])
        methods.append(dict(eid=eid,block=block,choices=choices))
    assert len(methods)==(97 if part=='dev' else 383)
    raw=json.dumps(methods,ensure_ascii=False,sort_keys=True,indent=1)+'\n'
    p=OUT/(part+'-plans.json')
    write(p,raw)
    print('plans',part,len(methods),hashlib.sha256(raw.encode()).hexdigest())
    return read(p)


def case(w,db,base,choices,nchecks,e,block):
    assert base['episode_id']==e
    task=db[e]
    act=base['actions']
    xyz=w.replay(task,act,base)
    road=task['reference_path']
    hist=[project(p,road) for p in xyz]
    first=next((i for i,(d,u) in enumerate(hist) if d>1.),None)
    common=dict(eid=e,scene=base['scene'],seed=100,block=block,native=base['success'],native_spl=base['spl'],
                departure=first,ever_off=int(first is not None))
    for clock,c in choices.items():
        row=dict(common,clock=clock,alarm=int(bool(c)),off=0,calls=c['calls'] if c else nchecks)
        if c:
            t=c['t']
            d,u=hist[t]
            assert act.startswith(c['actions'])
            row.update(t=t,dt=d,goal_t=w.geodesic(xyz[t]),off=int(d>1.),alarm_at_goal=int(w.geodesic(xyz[t])<3.),
                       delay_first=t-first if first is not None else None)
            if d>1.:
                most_recent=max(i for i in range(t) if hist[i][0]<=1.)
                row['delay_event']=t-(most_recent+1)
        for kind in ['early','recent']:
            r=dict(row,anchor=kind,available=int(bool(c and c[kind])),moves=0,at_anchor=0,
                   returned=0,nonterminal=0,recover_failure=0)
            if c and c[kind]:
                b=c[kind]['b']
                back=c[kind]['reverse']
                pos=w.trace(task,c['actions']+back)[-1]
                dh,sh=project(pos,road)
                err=math.dist(pos,xyz[b])
                goal=w.geodesic(pos)
                ok=d>1. and dh<=1.
                r.update(b=b,moves=len(back),db=hist[b][0],dh=dh,goal_h=goal,error=err,at_anchor=int(err<=.5),
                         returned=int(ok),nonterminal=int(ok and goal>=3.),progress=sh-u,
                         recover_failure=int(ok and goal>=3. and not base['success']))
            yield r


def summary(rows,control):
    assert len(rows)==len(control)==len({r['eid'] for r in rows})
    assert all(r['eid']==q['eid'] and r['alarm']>=q['alarm'] for r,q in zip(rows,control))
    active=[r for r in rows if r['alarm']]
    off=[r for r in active if r['off']]
    available=[r for r in active if r['available']]
    add=[r for r,q in zip(rows,control) if r['alarm'] and not q['alarm']]
    both=[q['t']-r['t'] for r,q in zip(rows,control) if q['alarm']]
    return dict(native=describe(rows,'native'),alarm_native=describe(active,'native'),
        extra_native=describe(add,'native'),extra_early=sum(v>0 for v in both),steps_saved=sum(both),
        first_delay=median(r['delay_first'] for r in off) if off else None,
        event_delay=median(r['delay_event'] for r in off) if off else None,
        alert_goal=sum(r['alarm_at_goal'] for r in active),
        delta_nonterminal=sum(r['nonterminal']-q['nonterminal'] for r,q in zip(rows,control)),
        add_nonterminal=sum(r['nonterminal'] and not q['nonterminal'] for r,q in zip(rows,control)),
        lost_nonterminal=sum(q['nonterminal'] and not r['nonterminal'] for r,q in zip(rows,control)),
        mean_progress=mean(r['progress'] for r in available) if available else None,
        **{key:sum(r[key] for r in rows) for key in ['alarm','ever_off','off','calls','available',
             'at_anchor','moves','returned','nonterminal','recover_failure']})


def main(part):
    assert part in ('dev','eval')
    plans=lock(part)
    db=task_list()[0]
    w=Walker(ROOT)
    rows=[]
    unequal=[]
    for p,(e,block,path,source) in zip(plans,records(part)):
        assert (p['eid'],p['block'])==(e,block)
        s=read(path)
        agent=read(source) if source else s
        assert s['seed']==agent['seed']==100 and agent['instruction']==s['instruction']
        base=agent['outcomes']['A'] if 'outcomes' in agent else agent
        if not base['actions'].startswith(s['prefix_actions']):
            assert source
            unequal.append(e)
            continue
        rows.extend(case(w,db,base,p['choices'],len(s['checks']),e,block))
    report=dict(unmatched=unequal)
    for name in sorted({r['block'] for r in rows}):
        out=report[name]={}
        for kind in ('early','recent'):
            def subset(mode):
                return [r for r in rows if r['block']==name and r['anchor']==kind and r['clock']==mode]
            baseline=subset('smooth')
            g=out[kind]={}
            for mode in CLOCKS:
                v=g[mode]=summary(subset(mode),baseline)
                print(name,kind,mode,compact(v['native']),*(v[k] for k in
                     ['alarm','off','available','returned','nonterminal','recover_failure','event_delay','delta_nonterminal']),
                     'extra',compact(v['extra_native']))
    table(HERE/(part+'.csv'),rows)
    dump(HERE/(part+'.json'),report)


if __name__=='__main__':main(sys.argv[1])
