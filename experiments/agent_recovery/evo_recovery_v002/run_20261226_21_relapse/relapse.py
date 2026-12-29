"""Offline audit of the old off-route segment. No model call and no route given to a policy."""
import argparse
from collections import Counter
from pathlib import Path
from statistics import median
import math
import os
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
def grp(n):
    folder,=BASE.glob('run_20261226_'+n+'_*')
    return folder
sys.path[:0]=[str(BASE),str(grp('05')),str(grp('03'))]
from paired import describe,table,read,dump,project
from partition import task_list
from geometry import Walker
from prepare import at


def yaw_error(ep,cmd,loc,arc):
    import numpy as np
    from habitat_sim.utils.common import quat_from_coeffs,quat_rotate_vector
    rot=quat_from_coeffs(np.asarray(ep['start_rotation']))
    face=quat_rotate_vector(rot,np.array([0.,0.,-1.]))
    angle=math.atan2(-face[0],-face[2])+math.radians(15*(cmd.count('L')-cmd.count('R')))
    v=at(np.asarray(ep['reference_path']),arc+1.25)-loc
    if math.hypot(v[0],v[2])<.25:return None
    theta=math.atan2(-v[0],-v[2])
    return math.degrees(abs((theta-angle+math.pi)%(2*math.pi)-math.pi))


def one(w,ep,s):
    arms=s['outcomes']
    if 'P' not in arms:return None
    route=ep['reference_path']
    t=s['steps']
    b=s['anchor']['frame']
    p=arms['P']
    h=p['handback']
    assert 0<b<t<h and h==arms['H']['handback']
    seq=p['actions'][:h]
    prefix=s['prefix_actions']
    assert seq.startswith(prefix) and seq==arms['H']['actions'][:h]
    xyz=w.replay(ep,p['actions'],p)
    d,u=project(xyz[h],route)
    dt,st=project(xyz[t],route)
    g=w.geodesic(xyz[h])
    data=dict(eid=s['eid'],scene=p['scene'],block=s['block'],seed=s['seed'],b=b,t=t,h=h,dt=dt,dh=d,goal=g,
           arc_gain=u-st,eligible=int(dt>1. and d<=1. and g>=3.),angle=yaw_error(ep,seq,xyz[h],u),
           before=prefix[b:],A=arms['A']['success'],A_spl=arms['A']['spl'])
    old=[x for x in xyz[b:t+1] if project(x,route)[0]>1.]
    for a in ('P','H'):
        trial=arms[a]
        poses=xyz if a=='P' else w.replay(ep,trial['actions'],trial)
        assert max(math.dist(i,j) for i,j in zip(poses[:h+1],xyz[:h+1]))<1e-5
        moves=trial['actions'][h:]
        common=len(os.path.commonprefix([moves,prefix[b:]]))
        after=[(i,pos,*project(pos,route)) for i,pos in enumerate(poses[h+1:h+33],1)]
        old_hit=next((i for i,loc,dist,arc in after if dist>1. and any(math.dist(loc,q)<=.5 for q in old)),None)
        alarm_hit=next((i for i,loc,dist,arc in after if dist>1. and math.dist(loc,xyz[t])<=1.),None)
        advance=any(i<=16 and dist<=1. and arc-u>=1. for i,loc,dist,arc in after)
        data[a]=trial['success']
        for field,value in [
            ('spl',trial['spl']),('resume',int(advance or (len(moves)<=16 and trial['success']))),
            ('common',common),('start',moves[:8]),('revisit',old_hit),('alarm',alarm_hit),
            ('left',int(any(dist>1. for _,_,dist,_ in after))),('feedback',trial['feedback'])]:
            data[a+'_'+field]=value
    return data


def summary(rs):
    data={'n':len(rs)}
    if not rs:return data
    angles=[r['angle'] for r in rs if r['angle'] is not None]
    data.update(start4=sum(q['b']<=4 for q in rs),heading_observed=len(angles),
             median_heading=median(angles) if angles else None,beyond45=sum(x>45 for x in angles),
             A=describe(rs,'A'))
    for arm in ('P','H'):
        vals=lambda k:[r[arm+'_'+k] for r in rs]
        revisiting=[r for r in rs if r[arm+'_revisit'] is not None]
        data[arm]=dict(describe(rs,arm),same_first=sum(x>0 for x in vals('common')),
            same_four=sum(x>=4 for x in vals('common')),median_same=median(vals('common')),
            left=sum(vals('left')),resume=sum(vals('resume')),revisit=len(revisiting),
            near_alarm=sum(x is not None for x in vals('alarm')),
            revisit_success=sum(q[arm] for q in revisiting),feedback=Counter(vals('feedback')))
    return data


def main():
    p=argparse.ArgumentParser()
    p.add_argument('n',choices=['12','17'])
    p.add_argument('group',choices=['development','full'])
    args=p.parse_args()
    sys.path.insert(0,str(grp(args.n)))
    from run import groups,checkpoint,path,STAGES
    dev=args.group=='development'
    blocks=groups()[:2 if dev else None]
    assert checkpoint(2).is_file()
    if args.n=='17':
        assert all((OUT/grp('18').name/f/'published.json').is_file() for f in ('local','terminal'))
    assert all((path(k,e)/'scored.json').is_file() for k,ids in enumerate(blocks) for e in ids)
    db=task_list()[0]
    rows=[]
    w=Walker(ROOT)
    for k,ids in enumerate(blocks):
        for e in ids:
            s=read(path(k,e)/'scored.json')
            assert e==s['eid'] and s['seed']==100 and s['block']==STAGES[k]
            r=one(w,db[e],s)
            if r:rows.append(r)
    result={}
    for name,stages in [('dev',STAGES[:2]),('open',['open']),('transfer',STAGES[3:])]:
        all_rows=[r for r in rows if r['block'] in stages]
        if not all_rows:continue
        rr=[r for r in all_rows if r['eligible']]
        result[name]={'opportunities':len(all_rows),'returned':summary(rr)}
        for key,rule in [('aligned',lambda q:q['angle']<=45),('oblique',lambda q:q['angle']>45)]:
            result[name][key]=summary([q for q in rr if q['angle'] is not None and rule(q)])
        print(name,result[name]['returned'])
    dest=OUT/HERE.name if dev else HERE
    dest.mkdir(exist_ok=True,parents=True)
    dump(dest/(args.n+'.json'),result)
    table(dest/(args.n+'.csv'),rows)

if __name__=='__main__':main()
