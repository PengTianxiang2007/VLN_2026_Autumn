"""Read scores only after each complete partition and verify every prompt against its locked choice."""
from collections import Counter
from statistics import mean
import math
import sys
from allocation import (HERE,BASE,ROOT,OUT,STAGES,read,digest,entries,only_prefix,stage,transition,
                        scorefile,result_path,hash_json)
from execute import arms
from cursor import decision,update,empty
from paired import describe,compact,compare,table,dump,project
from geometry import Walker
sys.path.insert(0,str(BASE/'run_20261226_05_transfer'))
from partition import task_list
from core.evo_handoff.stream import sample_before


def holm(values):
    lo,hi=sorted(values,key=values.get)
    v=min(1,values[lo]*2)
    return {lo:v,hi:max(v,values[hi])}


def sealed_rows(part):
    root=OUT/part
    tasks=root/'inputs.json'
    assert digest(tasks)==read(root/'launch.json')['protocol']['inputs']
    data=read(tasks)
    assert all((result_path(part,q['eid'])/'scored.json').is_file() for q in data if q['cell'])
    assert read(OUT/'dev/final.json')['policy']==hash_json(read(OUT/'dev/G2.json'))
    assert data==[only_prefix(q) for q in entries(part)]
    allocations={}
    for k in ([0,1] if part=='dev' else [2]):
        ids=[q for q in data if k==2 or q['block']==STAGES[k]]
        bank=read(OUT/'dev'/f'G{k}.json')
        source=root/f'assigned-{k}.json'
        assert digest(source)==read(root/f'published-{k}.json')['allocation']
        choices=stage(k,bank,ids)
        assert read(source)==dict(k=k,bank=bank,assignments=choices)
        allocations.update({r['eid']:r for r in choices})
        if k<2:assert transition(data,k)
    assert len(allocations)==len(data)
    return [(q,allocations[q['eid']]) for q in data]


def collect(part):
    tasks=sealed_rows(part)
    db=task_list()[0]
    w=Walker(ROOT)
    details,records=[],[]
    for r,choice in tasks:
        e=r['eid']
        ep=db[e]
        s=read(scorefile(r))
        a=s['outcomes']['A']
        assert (a['episode_id'],s['block'],s['seed'])==(e,r['block'],100)
        entry=dict(eid=e,block=r['block'],seed=100,scene=a['scene'],t=s['steps'],b=r.get('b'),
            alarm=int(r['alarm']),cell=r['cell'],choice=choice['choice'],feasible=int(r['cell'] is not None),
            monitor_calls=len(s['checks']),arm_seconds=0.,new_seconds=0.,actual_arms=0,
            monitor_seconds=s['monitor_seconds'],takeovers=int(choice['choice']=='S'),moves=0,elapsed=None,
            native=a['success'],native_spl=a['spl'],sol_full=None,sol_full_spl=None,sol_full_seconds=None,sol_full_moves=None)
        options={'A':a,'S':a,'T':a,'F':a}
        if r['cell']:
            t=r['t']
            folder=result_path(part,e)
            verified=read(folder/'scored.json')
            assert verified['commit']==digest(folder/'commit.json') and read(folder/'commit.json')==choice
            assert verified['eid']==e and verified['seed']==100
            assert s['prefix']==r['fingerprint']
            live=choice['choice']=='S'
            m={}
            actual={}
            seen={}
            for label,(back,text) in arms(r).items():
                q=verified['alias'].get(label,label)
                assert seen.setdefault((back,text),label)==q
                v=read(folder/(q+'.json'))
                assert verified['success'][q]==v['success']
                assert v['command']==text and v['actions'].startswith(r['before']+back)
                assert v['point']==m.setdefault(back,v['point']) and v['point']['slots']==sample_before(r['b'])
                h=v['handback']
                assert h==t+len(back) and h<len(v['actions'])==v['steps']<=500
                if q not in actual:actual[q]=w.replay(ep,v['actions'],v)
                xyz=actual[q]
                dt=project(xyz[t],ep['reference_path'])[0]
                dh,u=project(xyz[h],ep['reference_path'])
                g=w.geodesic(xyz[h])
                if label=='S':
                    entry.update(dt=dt,dh=dh,g=g,h=h,b_word=r['b_word'],t_word=r['t_word'],
                        returned=int(dt>1 and dh<=1),eligible=int(dt>1 and dh<=1 and g>=3),
                        deployed_return=int(live and dt>1 and dh<=1),anchor_gap=math.dist(xyz[h],xyz[r['b']]),
                        editable=int(bool(r['b_word'])),moves=len(back) if live else 0,elapsed=v['elapsed'] if live else None)
                progress=any(d<=1 and z-u>=1 for d,z in (project(x,ep['reference_path']) for x in xyz[h+1:h+17]))
                entry[label+'_16']=int(progress or (v['success'] and len(v['actions'])<=h+16))
                entry[label+'_first']=v['actions'][h:h+4]
                options[label]=v
                if q==label:
                    entry['arm_seconds']+=v['elapsed']
                    entry['new_seconds']+=v['total_seconds']
                    entry['actual_arms']+=1
                if label=='S':
                    entry['selected_eligible']=int(live and entry['eligible'])
                    entry['selected_progress16']=int(live and entry['S_16'])
                details.append(dict(eid=e,seed=100,block=r['block'],arm=label,alias=q if label!=q else '',
                    selected=int(live and label=='S'),executed=int(q==label),additional_seconds=v['total_seconds'] if label==q else 0.,
                    takeovers=1,moves=len(back),total_moves=len(back),since_takeover=v['elapsed'],
                    replay_seconds=v['total_seconds'],native=a['success'],native_spl=a['spl'],sol_full=None,sol_full_spl=None,
                    sol_full_moves=None,sol_full_seconds=None,success=v['success'],spl=v['spl'],progress=entry[label+'_16']))
            if r['cell']=='different':
                assert m['']['history']==m[r['correction']]['history'] and m['']['rng']==m[r['correction']]['rng']
                entry['effect_change']=options['S']['success']-options['T']['success']-options['nowS']['success']+options['nowT']['success']
        options['selected']=options[choice['choice']]
        for name,v in options.items():
            entry[name]=v['success']
            entry[name+'_spl']=v['spl']
        records.append(entry)
    return records,details


def report(rows):
    out=dict(n=len(rows))
    if not rows:return out
    out['decisions']=Counter(r['choice'] for r in rows)
    out['cells']=Counter(r['cell'] or 'no_arm' for r in rows)
    out['sums']={k:sum(r.get(k,0) for r in rows) for k in ('alarm','feasible','takeovers','moves','returned','eligible','deployed_return','selected_eligible',
        'selected_progress16','monitor_calls','monitor_seconds','arm_seconds','new_seconds','actual_arms')}
    for k in ('native','S','T','F','selected'):out[k]=describe(rows,k)
    for a,b in [('native','selected'),('S','selected'),('native','S'),('T','S'),('F','S')]:
        out[b+'_vs_'+a]=compare(rows,a,b,ci=True)
    for family,tests in [('mechanism',['S_vs_T','S_vs_F']),('whole',['selected_vs_native','selected_vs_S'])]:
        out[family]={m:holm({k:out[k][m] for k in tests}) for m in ('p_scene','p_episode')}
    phys=[v for v in rows if v['feasible']]
    if phys:
        out['diagnostic_progress16']={k:sum(x[k+'_16'] for x in phys) for k in ('S','T','F')}
        out['anchor_half']=sum(x['anchor_gap']<=.5 for x in phys)
    if all(x['cell']=='different' for x in rows):
        out['local_prompt']=compare(rows,'nowT','nowS')
        out['effect_change']=mean(x['effect_change'] for x in rows)
    return out


def main(part):
    rows,details=collect(part)
    groups={'dev':STAGES[:2]} if part=='dev' else {'open':('open',),'transfer':('transfer',),
                                                  'holdout':('holdout',),'paired_transfer':STAGES[3:]}
    info={}
    for name,stages in groups.items():
        g=[x for x in rows if x['block'] in stages]
        tmp=dict(all=report(g),different=report([r for r in g if r['cell']=='different']),
                 editable=report([r for r in g if r.get('editable')]),
                 feasible=report([r for r in g if r['feasible']]),returned=report([r for r in g if r.get('eligible')]),
                 selected_returned=report([r for r in g if r.get('selected_eligible')]))
        info[name]=tmp
        for a in ('all','different','returned'):
            v=tmp[a]
            if v['n']:print(name,a,*(k+' '+compact(v[k]) for k in ('native','selected','S','T','F')))
    table(HERE/(part+'_arms.csv'),details)
    table(HERE/(part+'.csv'),rows)
    dump(HERE/(part+'.json'),info)


if __name__=='__main__':main(sys.argv[1])
