"""Measure the instruction-by-order interaction, one independent unit per panorama."""
import math
import random
from collections import Counter,defaultdict
from statistics import mean
from importlib.util import spec_from_file_location,module_from_spec

from scan import (ROOT,BASE,HERE,OUT,ACTIONS,SCANS,SLOTS,read,digest,plan,selection)
from paired import table,dump
spec=spec_from_file_location('route_statistics',BASE/'run_20261226_04_crossed/report.py')
stats=module_from_spec(spec)
spec.loader.exec_module(stats)


def audit():
    _,s=plan()
    assert read(HERE/'design.json')==s
    signature=digest(HERE/'design.json')
    launch=read(OUT/'launch.json')
    assert launch['protocol']==dict(s,seal=signature)
    assert all(digest(ROOT/k)==v for k,v in launch['snapshot'].items())
    conditions=[]
    scans=[]
    for site in selection():
        e=site['eid']
        p=read(OUT/'episodes'/('episode-'+e)/'scored.json')
        assert (p['eid'],p['scene'],p['seed'],p['signature'])==(e,site['scene'],100,signature)
        q=dict(eid=e,scene=p['scene'],seed=100)
        ray={r['idx']:r['image'] for r in p['images'][:8]}
        scans.append(dict(q,seconds=p['seconds'],views=len(set(ray.values())),
              max_error=max(r['direction_delta'] for r in p['images']),
              max_movement=max(r['position_delta'] for r in p['images']),
              max_rgb_delta=max(r['rgb_absdiff'] for r in p['images'])))
        assert len(p['observations'])==len(s['schedule'])==10
        for test,m in zip(s['schedule'],p['observations']):
            assert all(m[k]==v for k,v in test.items())
            slots=SCANS[m['last']] if m['stage'] else [0]*8
            assert [ray[t] for t in slots]==m['images']
            r=m['record']
            a=r['initial'][0]
            assert p['codes'][ACTIONS.index(a)]==r['first']
            assert r['slots']==SLOTS and r['n_images']==9 and r['memory_index']==1
            v=r['raw']
            weights=[math.exp(t-max(v)) for t in v]
            conditions.append(dict(q,**test,actual=a,forward=int(a=='forward'),
                 correct=int(a==m['target']) if m['stage'] else None,
                 p_forward=weights[1]/sum(weights),mass=r['mass'],seconds=r['seconds'],
                 actions=' '.join(r['initial']),inputs=r['args'],current=ray[0],
                 last_image=m['images'][-1]))
    return scans,conditions


def pair(scans,conditions):
    out=[]
    for row in scans:
        data=[q for q in conditions if q['eid']==row['eid']]
        item=dict(row)
        for label in ['full','suffix','repeat']:
            answers={(q['order'],q['stage']):q for q in data if q['kind']==label}
            required=0
            correct=0
            for order in ('LR','RL'):
                first=answers[order,0 if label=='repeat' else 1]
                last=answers[order,0 if label=='repeat' else 2]
                if label=='full':
                    assert first['instruction']==last['instruction']
                    assert first['inputs']==last['inputs']
                if first['actual']==('right' if order=='LR' else 'left'):correct+=1
                correct+=last['forward']
                required+=int(first['actual']!=last['actual'])
                for field in ('forward','p_forward'):
                    delta=label+'_'+field
                    item[delta]=item.get(delta,0)+(last[field]-first[field])/2
            item[label+'_changed']=required
            item[label+'_correct']=correct
        assert item['repeat_forward']==item['repeat_p_forward']==0
        out.append(item)
    return out


def inference(rows,k):
    x=[int(2*r[k]) for r in rows]
    buildings=defaultdict(list)
    for r,v in zip(rows,x):buildings[r['scene']].append(v)
    groups=sorted((b,sum(v),len(v)) for b,v in buildings.items())
    rng=random.Random(26012)
    boot=[]
    for _ in range(10000):
        sample=rng.choices(groups,k=len(groups))
        boot.append(sum(q[1] for q in sample)/(2*sum(q[2] for q in sample)))
    boot.sort()
    return dict(delta=mean(x)/2,positive=sum(y>0 for y in x),negative=sum(y<0 for y in x),
                zero=x.count(0),p_site=stats.exact_signed(x),
                p_building=stats.exact_signed([q[1] for q in groups]),
                interval=[boot[249],boot[9749]])


def main():
    scans,conditions=audit()
    rows=pair(scans,conditions)
    info=dict(sites=len(scans),buildings=len(set(q['scene'] for q in scans)),
             calls=len(conditions),seconds=sum(q['seconds'] for q in conditions),
             total=sum(q['seconds'] for q in scans),min_views=min(q['views'] for q in rows),
             max_angle_vector=max(q['max_error'] for q in rows),
             max_movement=max(q['max_movement'] for q in rows),
             max_rgb_delta=max(q['max_rgb_delta'] for q in rows),
             min_mass=min(q['mass'] for q in conditions),primary=inference(rows,'full_forward'))
    print(info)
    for kind in ('full','suffix','repeat'):
        data=[q for q in conditions if q['kind']==kind]
        result=dict(correct=sum(q[kind+'_correct'] for q in rows),n=4*len(rows),
                    changed=sum(q[kind+'_changed'] for q in rows),contrasts=2*len(rows),
                    all_correct=sum(q[kind+'_correct']==4 for q in rows),
                    forward_delta=mean(q[kind+'_forward'] for q in rows),
                    probability_delta=mean(q[kind+'_p_forward'] for q in rows))
        cells={}
        for order in ('LR','RL'):
            for phase in ([0] if kind=='repeat' else [1,2]):
                cell=[q for q in data if q['order']==order and q['stage']==phase]
                assert len(cell)==len(rows) and len(set(q['eid'] for q in cell))==len(cell)
                cells[order+str(phase)]=dict(n=len(cell),target=cell[0]['target'],
                    counts=Counter(q['actual'] for q in cell),mean_p=mean(q['p_forward'] for q in cell))
        print(kind,result,{k:v['counts'] for k,v in cells.items()})
        info[kind]=dict(result,cells=cells)
    table(HERE/'probes.csv',conditions)
    table(HERE/'paired.csv',rows)
    dump(HERE/'summary.json',info)


if __name__=='__main__':main()
