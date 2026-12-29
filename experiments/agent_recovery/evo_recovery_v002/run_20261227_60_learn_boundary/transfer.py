"""Read executed endpoints only after the signed rule and the source study's own audit."""
from collections import defaultdict, Counter
import argparse
import csv
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
from statistics import mean
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
sys.path[:0]=[str(BASE),str(ROOT)]
from paired import read,describe,table,dump,compact
from scripts.evo_workers import digest
from core import evo_boundary as b
from core.evo_continuation.episode import hash_json
spec=spec_from_file_location('task_contrast',BASE/'run_20261226_04_crossed/report.py')
stats=module_from_spec(spec)
spec.loader.exec_module(stats)

GROUPS={52:['r2r','rxr'],53:['middle'],54:['ends','middle'],55:['open','r2r','rxr']}
EXPECTED={'52/r2r':39,'52/rxr':48,'53/middle':63,'54/ends':63,'54/middle':63,
          '55/r2r':100,'55/rxr':100,'55/open':100}
METHODS=('C','H','R','first','pool','manual','final')


def csv_rows(path):
    with path.open() as f:return list(csv.DictReader(f))


def release(seal):
    file=HERE/'decisions.json'
    assert digest(file)==seal
    x=read(file)
    assert x['sha']==digest(HERE/'design.json') and x['angles']==list(b.ANGLES)
    assert hash_json(x['state'])==x['policy'] and b.fit(x['state'])==x['choices'][4]
    assert len(x['choices'])==5 and x['choices'][0]==[b.COLD]*13
    assert (x['pool']==b.WARM)==(sum(x['state'])>0)
    return x


def chosen(r,n,pol):
    if n==55 and int(r['physical'])==0:
        fixed=r['choice']
        assert fixed==('D' if int(r['takeovers']) else 'A')
        return None,{m:fixed for m in METHODS}
    beta=int(r['net_after_forward' if n==55 else 'angle'])
    assert beta in b.ANGLES
    if n==55:assert beta==b.sector(r['plan'])[1]
    manual=b.WARM if beta<=45 else b.COLD
    assert manual==r['choice' if n==55 else 'policy']
    return beta,dict(C=b.COLD,H=b.WARM,R='repeat',first=pol['choices'][1][beta//15],
                      pool=pol['pool'],manual=manual,final=pol['choices'][4][beta//15])


def load_study(n,g,pol):
    source,=BASE.glob('run_*_'+str(n)+'_*')
    assert (source/'summary.json').exists(),f'Wait for {n} unblinding'
    key=f'{n}/{g}'
    prefix=g+'_' if n==52 else ''
    path=source/(prefix+'arms.csv')
    primary=source/(prefix+('paired.csv' if n==55 else 'choices.csv' if n==52 else 'conditions.csv'))
    trials=csv_rows(path)
    def keep(r):
        if n==55:return r['block']==g
        if n==52:return True
        return r['state'] in (('aligned','side') if g=='ends' else ('deg30','deg60'))
    def uid(r):return (r['eid'],r.get('state','online'))
    roles={}
    for i,t in enumerate(trials,2):
        if not keep(t):continue
        u=uid(t)+(t['role' if n==55 else 'arm'],)
        assert u not in roles
        roles[u]=(t,i)
    records=[]
    for r in csv_rows(primary):
        if not keep(r):continue
        beta,arms=chosen(r,n,pol)
        x=dict(group=key,scene=r['scene'],eid=r['eid'],seed=100,state=uid(r)[1],angle=beta,
               native=int(r['native']),native_spl=float(r['native_spl']),takeovers=int(r['takeovers']),
               moves=int(r['moves']),total_moves=int(r['moves']),source=str(path.relative_to(BASE)),
               sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None)
        for name,arm in arms.items():
            t,i=roles[uid(r)+(arm,)]
            assert r['seed']==t['seed']=='100' and r['scene']==t['scene']
            assert int(t['moves'])==x['moves'] and int(t['takeovers'])==x['takeovers']
            assert int(t['native'])==x['native'] and float(t['native_spl'])==x['native_spl']
            field=arm if beta is not None else 'live'
            assert int(t['success'])==int(r[field]) and float(t['spl'])==float(r[field+'_spl'])
            if n!=55:assert int(t['angle'])==beta
            x[name]=int(t['success'])
            x[name+'_spl']=float(t['spl'])
            x[name+'_arm']=arm
            x[name+'_line']=i
            if name=='final':
                x['steps']=int(t['steps'])
                sec=t['seconds_since_takeover'] if n==55 else t['since_takeover']
                x['seconds']=float(sec) if sec else None
                x['time_from']=('none' if not x['takeovers'] else 'first_takeover' if n!=55 or int(t['chosen']) else 'control_return')
                if x['takeovers']:assert x['seconds']>0
        assert (x['manual'],x['manual_spl'])==(int(r['live' if n==55 else 'chosen']),float(r['live_spl' if n==55 else 'chosen_spl']))
        records.append(x)
    return records,{str(p.relative_to(BASE)):digest(p) for p in (path,primary,source/'summary.json')}


def summarize(data):
    tasks=defaultdict(list)
    name=data[0]['group']
    views=1 if name.startswith('55/') else 2
    for r in data:tasks[r['scene'],r['eid']].append(r)
    assert len(tasks)==EXPECTED[name]==len({v[1] for v in tasks})
    pairs=[]
    for (scene,eid),group in tasks.items():
        assert len(group)==len(set(v['state'] for v in group))==views
        assert len(set((r['native'],r['native_spl']) for r in group))==1
        q=dict(eid=eid,scene=scene,native=group[0]['native'],native_spl=group[0]['native_spl'])
        for k in (*METHODS,):
            q[k]=mean(r[k] for r in group)
            q[k+'_spl']=mean(r[k+'_spl'] for r in group)
        pairs.append(q)
    result=dict(tasks=len(tasks),conditions=len(data),views=views,native=describe(pairs,'native'),
                scores={a:describe(data,a) for a in METHODS},
                assigned=Counter(r['final_arm'] for r in data),takeovers=sum(r['takeovers'] for r in data),
                moves=sum(r['moves'] for r in data),
                seconds={key:sum(q['seconds'] or 0 for q in data if q['time_from']==key)
                         for key in ('first_takeover','control_return')})
    result['vs']={}
    for k in ('native',*METHODS[:-1]):
        result['vs'][k]=dict(win=sum(r['final']>r[k] for r in data),loss=sum(r['final']<r[k] for r in data),
               delta_sr=mean(r['final']-r[k] for r in data),delta_spl=mean(r['final_spl']-r[k+'_spl'] for r in data),
               changed=sum(r['final_arm']!=r[k+'_arm'] for r in data) if k!='native' else None)
    if name.startswith('52/'):
        result['main']=stats.crossover(pairs,'final','manual')
        assert abs(result['vs']['manual']['delta_sr']-result['main']['delta_sr'])<1e-9
    return result


def evaluate(n,seal):
    pol=release(seal)
    rows=[]
    summaries={}
    hashes={}
    for label in GROUPS[n]:
        data,h=load_study(n,label,pol)
        key=f'{n}/{label}'
        rows+=data
        hashes.update(h)
        q=summaries[key]=summarize(data)
        print(key,compact(q['native']),'manual',compact(q['scores']['manual']),
              'G4',compact(q['scores']['final']),q['vs']['manual'])
    if n==52:
        for p in ('p_episode','p_scene'):
            a,c=sorted((r['main'] for r in summaries.values()),key=lambda v:v[p])
            a[p+'_holm']=min(1.,2*a[p])
            c[p+'_holm']=max(c[p],a[p+'_holm'])
    table(HERE/f'transfer{n}.csv',rows)
    dump(HERE/f'transfer{n}.json',dict(decisions=seal,source=hashes,groups=summaries))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--seal',required=True)
    p.add_argument('studies',nargs='*',type=int)
    a=p.parse_args()
    for n in a.studies or GROUPS:evaluate(n,a.seal)
