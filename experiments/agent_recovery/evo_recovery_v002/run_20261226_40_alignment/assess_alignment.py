"""Compare the same visual-history and prompt conditions across final headings."""
import math
from contrast import (BASE,OUT,HERE,ARC,ROOT,FACE,START,read,digest,inputs,path,folder,STAGES,letters)
from report_facing import summary,geom
from geometry import Walker
from partition import task_list
from paired import compare,describe,table,dump,compact
from core.evo_handoff.stream import sample_before


def from_arm(p,label):
    v=read(p/(label+'.json'))
    assert read(p/'scored.json')['success'][label]==v['success']
    return v


def physical(r):
    e=r['eid']
    current=OUT/'episodes'/('episode-'+e)
    prior=folder(r['part'],e)
    b,v=[from_arm(prior,a) for a in ('B','V')]
    p=from_arm(current,'B') if r['plans'] else b
    src=r['source']
    if src.startswith('29_'):
        h=from_arm(ARC/'episodes'/('episode-'+e),src[3:])
    elif src=='40_V':
        h=from_arm(current,'V')
    else:
        assert src=='22_V' and not r['plans']
        h=v
    assert b['point']==v['point']
    assert math.dist(p['point']['xyz'],b['point']['xyz'])<1e-5
    rest=r['correction'][len(r['arrival']):]
    assert set(rest)<=set('LR')
    dot=lambda x,y:sum(u*v for u,v in zip(x,y))
    rot=p['point']['rotation']
    base=b['point']['rotation']
    angular=2*math.degrees(math.acos(min(1.,abs(dot(rot,base))/math.sqrt(dot(rot,rot)*dot(base,base)))))
    steps=(rest.count('L')-rest.count('R')+12)%24-12
    assert abs(angular-15*abs(steps))<.01,(e,angular,steps)
    assert p['point']['rng']==h['point']['rng']==v['point']['rng']
    assert h['slots']==v['slots']==sample_before(r['b'])
    assert not b['slots'] and not p['slots']
    for k in ('rgb','depth','prefix','xyz'):
        assert p['point'][k]==h['point'][k]
    for a in (p,h):
        assert a['actions'][:a['handback']]==r['before']+r['correction']
    return dict(P=p,H=h,B=b,V=v)


def all_rows():
    manifest=OUT/'cases.json'
    assert digest(manifest)==read(OUT/'launch.json')['protocol']['manifest']
    cases={x['eid']:x for x in read(manifest)}
    assert len(cases)==79 and all((OUT/'episodes'/('episode-'+e)/'scored.json').is_file()
             for e,r in cases.items() if r['plans'])
    assert all((ARC/'episodes'/('episode-'+e)/'scored.json').is_file() for e,r in cases.items() if r['source'].startswith('29_'))
    data=[]
    w=Walker(ROOT)
    db=task_list()[0]
    for part in ('dev','eval'):
        for k,e in inputs(part):
            s=read(path(k,e)/'scored.json')
            prior=s['outcomes']
            r=cases.get(e)
            row=dict(eid=e,seed=100,scene=prior['A']['scene'],block=STAGES[k],possible=int(r is not None),
                      alarm=int(s['context'] is not None),sol_full=None,sol_full_spl=None,sol_full_seconds=None,sol_full_moves=None)
            assert bool(s['anchor'])==bool(r)
            arms=dict(prior)
            if r:
                assert letters(s['anchor']['actions'])==r['correction']
                x=physical(r)
                arms.update(x)
                changed=dict(s,outcomes=dict(arms,P=dict(x['P'],feedback='NA',gap=prior['P']['gap']),
                                     H=dict(x['H'],feedback='NA')))
                row.update(t=s['steps'],b=r['b'],source=r['source'],**geom(w,db[e],changed,x))
                for a in ('P','H'):
                    row[a+'_same_first']=int(prior[a]['initial']==x[a]['initial'])
                    row[a+'_same_path']=int(prior[a]['actions']==x[a]['actions'])
                row['old_slots']=int(bool(prior['H']['slots']))
            fallback='D' if 'D' in prior else 'A'
            for name in ('A','D','P','H','B','V','oldP','oldH'):
                alt=name[3:] if name.startswith('old') else name
                tag=alt if alt in arms else fallback
                v=prior[tag] if name.startswith('old') else arms[tag]
                assert v['episode_id']==e
                row.update({name:v['success'],name+'_spl':v['spl'],name+'_moves':v['moves'],
                    name+'_takeovers':int(tag!='A'),name+'_elapsed':v['elapsed']-v.get('verify_seconds',0) if tag!='A' else None,
                    name+'_capped':int(len(v['actions'])==500),name+'_effective':tag})
                ok=not r or tag in ('A','D') or len(v['actions'])-v['handback']<=500-arms['P']['handback']
                row[name+'_budget']=v['success'] if ok else 0
                row[name+'_budget_spl']=v['spl'] if ok else 0.
            data.append(row)
    assert len(data)==297
    return data


def analyze(rr):
    out=summary(rr)
    if not rr:return out
    for a,b in (('P','B'),('H','V')):out[b+'_budget_vs_'+a]=compare(rr,a+'_budget',b+'_budget')
    for a in ('P','H'):
        valid=[r for r in rr if r['possible'] and (a=='P' or r['old_slots'])]
        out['old'+a]=dict(whole=describe(rr,'old'+a),same_initial=sum(x[a+'_same_first'] for x in valid),
                          same_all=sum(x[a+'_same_path'] for x in valid),
                          paired=compare(valid,'old'+a,a))
    return out


if __name__=='__main__':
    records=all_rows()
    groups={}
    for label,parts in [('dev',STAGES[:2]),('open',STAGES[2:3]),('transfer',STAGES[3:])]:
        rr=[r for r in records if r['block'] in parts]
        groups[label]=dict(all=analyze(rr),possible=analyze([q for q in rr if q['possible']]),
              returned=analyze([q for q in rr if q.get('stationary') and q['alternative']]))
        for k,d in groups[label].items():
            if d['n']:print(label,k,*(tag+' '+compact(d[tag]) for tag in ('A','P','H','B','V')))
    table(HERE/'paired.csv',records)
    dump(HERE/'summary.json',groups)
