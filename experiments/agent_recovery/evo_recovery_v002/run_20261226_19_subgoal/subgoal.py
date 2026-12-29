"""Secondary outcome only. Nothing here is imported by an online policy."""
import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.parent.relative_to(ROOT/'experiments')

def group(i):
    name=f'run_20261226_{i}_*'
    p,=HERE.parent.glob(name)
    return p

sys.path[:0]=[str(HERE.parent), str(group("05")), str(group("03"))]
from paired import project,read,dump,table,describe
from partition import task_list,ASSET
from fetch_alignment import valid,FILE


def source():
    raw=(ASSET.parent/'FG-R2R'/FILE).read_bytes()
    assert valid(raw)
    return task_list()[0],{g['path_id']:g for g in json.loads(raw)}


def marks(ep,fg):
    g=fg[ep['trajectory_id']]
    text=ep['instruction']['instruction_text']
    rr=ep['reference_path']
    assert len(g['path'])==len(rr) and g['scan']==Path(ep['scene_id']).stem
    assert g['instructions'].count(text)==1
    i=g['instructions'].index(text)
    segments=g['chunk_view'][i]
    arc=[0.]
    for a,b in zip(rr,rr[1:]):arc.append(arc[-1]+math.dist(a,b))
    if any(not 1<=l<=r<=len(rr) for l,r in segments):return None
    ends=[r-1 for l,r in segments]
    if ends!=sorted(ends):return None
    return ends,arc


def target(ep,fg,pos,node):
    m=marks(ep,fg)
    if not m:return dict(status='invalid_segments')
    ends,arc=m
    rr=ep['reference_path']
    s=project(pos,rr)[1] if node is None else arc[node]
    for j,k in enumerate(ends):
        distance=math.dist(pos,rr[k])
        if arc[k]-s>1 and distance>1:
            return dict(status='final' if k==len(rr)-1 else 'middle',
                        target=k,chunk=j,remain=arc[k]-s,distance=distance)
    return dict(status='no_target')


def score(record,ep,h,z,key,v):
    record[key]=v['success']
    record[key+'_spl']=v['spl']
    if 'target' not in z:return
    assert len(v['xyz'])==h+len(v['actions'])+1
    dest=ep['reference_path'][z['target']]
    after=v['xyz'][h+1:]
    assert math.dist(v['xyz'][h],dest)>1.
    hit=next((i for i,p in enumerate(after,1) if math.dist(p,dest)<=1.),None)
    if hit is None and v['success'] and z['status']=='final':hit=len(after)
    record[key+'_any']=int(hit is not None)
    record[key+'_32']=int(hit is not None and hit<=32)
    record[key+'_first_at']=hit


def episode(db,fg,name,eid,h,arms,stage=None,node=None):
    start=arms['original']
    common=start['xyz'][:h+1]
    assert start['point']['goal_dist']>=3 and common[-1]==start['point']['xyz']
    ep=db[eid]
    z=target(ep,fg,common[-1],node)
    rec=dict(group=name,eid=eid,seed=100,scene=start['scene'],phase=stage,h=h,**z)
    for k,v in arms.items():
        assert v['episode_id']==eid and v['xyz'][:h+1]==common and v['point']==start['point']
        score(rec,ep,h,z,k,v)
    return rec


def controlled(db,fg):
    for label,index,total in [('StreamVLN','03',41),('ASENA','09',22)]:
        with (group(index)/'paired.csv').open() as f:
            rows=[r for r in csv.DictReader(f) if int(r['moving'])]
        assert len(rows)==total
        for r in rows:
            eid=r['eid']
            names=dict(original=index,residual=index,history='06b' if index=='03' else index,
                       repeat='08' if index=='03' else index)
            arms={}
            for k,g in names.items():
                d=OUT/group(g).name/'episodes'/('episode-'+eid)
                meta=read(d/'scored.json')
                file=meta.get('alias',{}).get(k,k)
                arms[k]=read(d/(file+'.json'))
                assert meta['seed']==100 and meta['success'][k]==arms[k]['success']
            yield episode(db,fg,label,eid,int(r['h']),arms)


def crossed(db,fg):
    base=OUT/group('04').name
    items=read(base/'anchors.json')
    assert len(items)==109 and all((base/'episodes'/('episode-'+e['eid'])/'scored.json').exists() for e in items)
    for e in items:
        eid=e['eid']
        for position,other in [('early','late'),('late','early')]:
            p=e['points'][position]
            d=base/'episodes'/('episode-'+eid)/position
            arms={k:read(d/(arm+'.json')) for k,arm in [
                ('original','original'),('matched',position),('swapped',other)]}
            yield episode(db,fg,'crossed',eid,p['h'],arms,position,p['node'])


def summarize(rows,labels):
    info={'coverage':dict(Counter(r['status'] for r in rows))}
    for section in ('usable','middle','final'):
        rr=[r for r in rows if 'target' in r and section in ('usable',r['status'])]
        res=dict(n=len(rr),episodes=len(set(r['eid'] for r in rr)))
        if rr:
            for arm in labels:
                cells=Counter(str(r[arm+'_32'])+str(r[arm]) for r in rr)
                res[arm]=dict(describe(rr,arm),hit32=sum(r[arm+'_32'] for r in rr),
                       ever=sum(r[arm+'_any'] for r in rr),hit32_terminal=dict(cells))
        info[section]=res
    return info


def main():
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['controlled','crossed'])
    mode=p.parse_args().mode
    db,fg=source()
    rows=list((controlled if mode=='controlled' else crossed)(db,fg))
    if mode=='controlled':
        labels=['original','residual','history','repeat']
        info={k:summarize([r for r in rows if r['group']==k],labels) for k in ('StreamVLN','ASENA')}
    else:
        labels=['original','matched','swapped']
        count=Counter(r['eid'] for r in rows if 'target' in r)
        full=[r for r in rows if count[r['eid']]==2]
        info={'all':summarize(rows,labels),'both':summarize(full,labels)}
        for phase in ('early','late'):
            info[phase]=summarize([r for r in full if r['phase']==phase],labels)
    for key,v in info.items():
        print(key,v['coverage'])
        for sub in ('usable','middle','final'):
            s=v[sub]
            if s['n']:print(sub,s['n'],*(f"{k} {s[k]['hit32']}/{s[k]['ever']}/{s[k]['success']}" for k in labels))
    table(HERE/(mode+'.csv'),rows)
    dump(HERE/(mode+'.json'),info)

if __name__=='__main__':main()
