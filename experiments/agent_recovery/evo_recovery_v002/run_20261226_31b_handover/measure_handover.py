"""Evaluate handback timing after a real alert, retaining failures and all control arms."""
import sys
from collections import Counter
import math
from statistics import mean
from stages import HERE,BASE,ROOT,OUT,FACE,OLD,STAGES,case,origin,scheduled,path,digest,read
from paired import table,dump,compact,describe,compare,project
from geometry import Walker
from core.evo_turnback.revisit import observed
sys.path[:0]=[str(BASE/'run_20261226_27_avoid'),str(BASE/'run_20261226_05_transfer')]
from partition import task_list
from report import holm

LABELS=('A','D','W','T','B','V','R')


def measure(w,ep,s,v):
    a=v['actions']
    t=s['steps']
    h=v['handback']
    assert h==t+v['moves'] and v['moves']<=64 and t<=h<len(a)<=500 and a[:t]==s['prefix_actions']
    xyz=w.replay(ep,a,v)
    route=ep['reference_path']
    d=project(xyz[t],route)[0]
    dh,sh=project(xyz[h],route)
    g=w.geodesic(xyz[h])
    progress=any((p<=1 and a-sh>=1) for p,a in (project(z,route) for z in xyz[h+1:h+17]))
    f=dict(goal=g,dt=d,dh=dh,returned=int(d>1 and dh<=1),eligible=int(d>1 and dh<=1 and g>=3),
           resume=int(progress or (len(xyz)-h-1<=16 and v['success'])))
    if s['anchor'] and 'F' in a[t:h]:
        prev=[p for p in xyz[s['anchor']['frame']:t+1] if project(p,route)[0]>1]
        recent=xyz[h+1:h+33]
        off=[p for p in recent if project(p,route)[0]>1]
        f.update(path=int(any(math.dist(z,b)<=.5 for z in off for b in prev)),
              near=int(any(math.dist(p,xyz[t])<=1 for p in recent)),
              outside=int(any(math.dist(p,xyz[t])<=1 for p in off)),
              local=observed(a[t:h],a[h:h+32]).label())
    return xyz[h],f


def collect(stage):
    directory=OUT/stage
    assert digest(directory/'cases.json')==read(directory/'launch.json')['protocol']['manifest']
    tasks={q['eid']:q for q in read(directory/'cases.json')}
    def place(e):return directory/'episodes'/('episode-'+e)
    assert all((place(e)/'scored.json').is_file() for e,r in tasks.items() if r['plans'])
    data=[]
    w=Walker(ROOT)
    db=task_list()[0]
    for k,e in scheduled(stage):
        s=read(path(k,e)/'scored.json')
        r=case(stage,k,e)
        assert r==tasks.get(e)
        choices={'A':s['outcomes']['A']}
        chosen=dict.fromkeys(LABELS,'A')
        if r:
            choices['D']=s['outcomes']['D']
            if r['back']:
                for key in ('B','V'):choices[key]=read(origin(stage,e)/(key+'.json'))
            for key in r['plans']:
                v=read(place(e)/(key+'.json'))
                assert read(place(e)/'scored.json')['success'][key]==v['success']
                assert max(v['slots'])<r['b'] and v['episode_id']==e
                if key=='R':
                    assert v['actions'][:v['handback']]==r['before']+r['back']+v['turn']
                    assert v['point']['start']==r['approach']
                if key=='T':assert v['actions'][:v['handback']]==r['before']+v['turn']
                if key=='W':assert v['actions'][:v['handback']]==r['before']
                choices[key]=v
            chosen.update(D='D',W='W' if 'W' in choices else 'D')
            chosen['T']='T' if 'T' in choices else chosen['W']
            if r['back']:chosen.update(B='B',V='V',R='R' if 'R' in choices else 'V')
            else:chosen.update(B='D',V=chosen['W'],R=chosen['T'])
        m={a:measure(w,db[e],s,v) for a,v in choices.items() if a!='A'}
        row=dict(eid=e,seed=100,block=s['block'],scene=choices['A']['scene'],alarm=int(bool(r)),t=s['steps'],
             b=r['b'] if r else None,feasible=int(bool(r and r['back'])),sol_full=None,sol_full_spl=None,
             sol_full_moves=None,sol_full_seconds=None,monitor_seconds=s['monitor_seconds'],monitor=len(s['checks']))
        row['decision_seconds']=s.get('decision_seconds')
        for a,key in chosen.items():
            v=choices[key]
            assert v['episode_id']==e
            row.update({a:v['success'],a+'_spl':v['spl'],a+'_moves':v['moves'],a+'_takeovers':int(key!='A'),
                a+'_elapsed':v['elapsed']-v.get('verify_seconds',0.) if key!='A' else None,a+'_effective':key,
                a+'_capped':int(len(v['actions'])==500),a+'_turns':len(v.get('turn',''))})
            row[a+'_reuse']=v.get('reuse')
            row[a+'_estimated']=int(bool(v.get('reuse')))
            row[a+'_probe_calls']=v.get('calls')
            if key in ('T','R'):
                row[a+'_probe_skipped']=int(not v['calls'])
                if not v['calls']:assert (r['t'] if key=='T' else r['u'])==499
            row[a+'_prefix_match']=int(v.get('replay_match',True))
            row[a+'_start_seconds']=v.get('setup_seconds')
            row[a+'_steering_seconds']=v.get('steer_seconds')
            row[a+'_new_seconds']=v.get('total_seconds')
            if key in m:row.update({a+'_'+tag:val for tag,val in m[key][1].items()})
        if r:
            row['t_drift']=math.dist(m[chosen['T']][0],m['D'][0])
            assert row['t_drift']<1e-5
            if r['back']:
                row['u_drift']=math.dist(m[chosen['R']][0],m['B'][0])
                assert row['u_drift']<1e-5
                row['eligible']=int(row['V_eligible'] and row['R_eligible'])
        data.append(row)
    return data


def totals(rr):
    out=dict(n=len(rr))
    if not rr:return out
    for a in LABELS:
        v=describe(rr,a)
        v.update(takeovers=sum(r[a+'_takeovers'] for r in rr),moves=sum(r[a+'_moves'] for r in rr),
              seconds=sum(r[a+'_elapsed'] or 0. for r in rr),turns=sum(r[a+'_turns'] for r in rr),
              estimates=sum(r[a+'_estimated'] for r in rr),
              estimated_seconds=sum(r[a+'_elapsed'] for r in rr if r[a+'_estimated']),
              probe_skipped=sum(r.get(a+'_probe_skipped',0) for r in rr),
              capped=sum(r[a+'_capped'] for r in rr),ops=Counter(r[a+'_effective'] for r in rr))
        for tag in ('returned','resume','path','outside','near'):
            obs=[r[a+'_'+tag] for r in rr if a+'_'+tag in r]
            if obs:v[tag]=sum(obs)
        v['local']=Counter(r[a+'_local'] for r in rr if a+'_local' in r)
        out[a]=v
    for x,y in [('A','R'),('D','R'),('T','R'),('W','T'),('V','R'),('B','R'),('D','T')]:
        out[y+'_vs_'+x]=compare(rr,x,y,ci=(y=='R' or x=='W'))
    return out


def summary(rr):
    valid=[r for r in rr if r['feasible']]
    out=dict(all=totals(rr),alerts=totals([r for r in rr if r['alarm']]),feasible=totals(valid),
             returned=totals([r for r in valid if r['eligible']]),
             turned=totals([r for r in valid if r['R_turns']]))
    same=[q for q in rr if q['T_prefix_match'] and q['R_prefix_match']]
    out['mismatch']=[q['eid'] for q in rr if q not in same]
    if out['mismatch']:out['matched']=totals(same)
    for label,g,keys in [('local','feasible',['R_vs_V','T_vs_W']),('task','all',['R_vs_A','R_vs_D','R_vs_T'])]:
        if out[g]['n']:out[label+'_holm']={p:holm({q:out[g][q][p] for q in keys}) for p in ('p_episode','p_scene')}
    return out


def main():
    stage=sys.argv[1]
    rows=collect(stage)
    out={}
    for tag,blocks in [('dev',STAGES[:2]),('open',('open',)),('transfer',('transfer',))]:
        rr=[r for r in rows if r['block'] in blocks]
        if not rr:continue
        d=summary(rr)
        out[tag]=d
        for g in ('all','feasible','returned'):
            v=d[g]
            if v['n']:print(tag,g,*(a+' '+compact(v[a]) for a in LABELS))
    table(HERE/(stage+'.csv'),rows)
    dump(HERE/(stage+'.json'),out)


if __name__=='__main__':main()
