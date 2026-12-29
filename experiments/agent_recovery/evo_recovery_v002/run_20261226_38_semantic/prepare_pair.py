"""Plan only from the native prefix, reference geometry and fixed text alignment."""
from collections import Counter
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
BASE=HERE.parent
CROSS='run_20261226_04_crossed'
TRAIN='run_20261226_05_transfer'
ALARM='run_20261226_12_resume'
ITERS='run_20261226_28_arc'
DECISIONS='run_20261226_29_arc_eval'
sys.path[:0]=[str(BASE),str(BASE/CROSS),str(BASE/'run_20261226_19_subgoal')]
from geometry import Walker
from anchors import anchors,CTRL,key,write
from subgoal import source
from paired import read,project
from prepare import project as departure


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cohort():
    assert (OUT.parent/ITERS/'G4.json').is_file() and (OUT.parent/DECISIONS/'decisions.json').is_file()
    raw=OUT.parent/CROSS/'anchors.json'
    assert digest(raw)=='a449ff056b3bcacbde82b36bdddd1ae886e9b80c16e267274edf51dc3026858a'
    dev=read(raw)
    assert len(dev)==109
    for s in dev:
        e=s['eid']
        if s['src']=='open':
            path=OUT.parent/ALARM/'open'/('episode-'+e)/'scored.json'
        else:path=OUT.parent/CROSS/'episodes'/('episode-'+e)/'native.json'
        yield e,'old_'+s['src'],path
    path=BASE/ALARM/'partition.csv'
    assert digest(path)=='64d0f7ea82ef66515fa42fff1e8003836a7f2d7e36452ac249d629ed7c27e464'
    with path.open() as f:
        for s in csv.DictReader(f):
            block=s['stage']
            if block=='open':continue
            e=s['eid']
            yield e,block,OUT.parent/ALARM/block/('episode-'+e)/'scored.json'
    path=BASE/TRAIN/'holdout.txt'
    assert digest(path)=='2b3805688d75658611eecde8419e5762c769e2894ceb49214118e5dba7a5cafe'
    for e in path.read_text().split():
        yield e,'holdout',OUT.parent/TRAIN/'holdout'/('episode-'+e)/'scored.json'


def route(w,ep,p,prefix):
    import habitat_sim as hs
    import numpy as np
    from habitat_sim.utils.common import quat_rotate_vector,quat_to_coeffs
    w.create(ep)
    nav,agent=w.nav,w.robot
    seq=[]
    def do(a):
        agent.act(CTRL[a])
        seq.append(a)
    def yaw(v):return math.atan2(-v[0],-v[2])
    def diff(v,u):return (yaw(v)-yaw(u)+math.pi)%(2*math.pi)-math.pi
    def look():return quat_rotate_vector(agent.get_state().rotation,np.asarray([0.,0.,-1.]))
    rr=np.asarray(ep['reference_path'],dtype=np.float32)
    j=p['node']
    try:
        for a in prefix:do('SFLR'.index(a))
        finder=hs.GreedyGeodesicFollower(nav,agent,.25)
        try:plan=finder.find_path(nav.snap_point(rr[j]))
        except hs.errors.GreedyFollowerError:return 'planning_failure'
        if not plan or plan[-1] is not None:return 'no_plan'
        for control in plan[:-1]:do(CTRL.index(control))
        incoming=rr[j]-rr[j-1]
        if np.linalg.norm(incoming[[0,2]])<.05:return 'heading_undefined'
        n=round(diff(incoming,look())/math.radians(15))
        for _ in range(abs(n)):do(2 if n>0 else 3)
        st=agent.get_state()
        p.update(t=len(prefix),moves=len(seq)-len(prefix),h=len(seq),
            xyz=st.position.tolist(),rotation=quat_to_coeffs(st.rotation).tolist(),
            actions=seq,node_error=math.dist(st.position,rr[j]),goal_dist=w.geodesic(st.position),
            heading_error=abs(math.degrees(diff(incoming,look()))))
        if p['h']>=500 or p['moves']>64:return 'budget'
        if p['node_error']>.30:return 'projection_error'
        if p['goal_dist']<3:return 'terminal'
        assert 0<p['moves'] and p['heading_error']<=7.51
        return 'ready'
    finally:
        agent.close()


def process(e,group,path,w,ep,fg):
    obj=read(path)
    a=obj.get('outcomes',{}).get('A',obj)
    scene=Path(ep['scene_id']).stem
    text=ep['instruction']['instruction_text']
    assert e==a['episode_id'] and a['scene']==scene and obj['seed']==100 and obj['instruction']==text
    seq=a['actions']
    assert set(seq)<=set('SFLR')
    row=dict(eid=e,scene=scene,group=group,source=str(path.relative_to(ROOT)),sha=digest(path))
    try:status,points=anchors(ep,fg[ep['trajectory_id']])
    except ValueError:status,points='lemma',None
    if not points:return dict(row,status=status),None
    import numpy as np
    rr=np.asarray(ep['reference_path'],dtype=np.float64)
    xyz=w.trace(ep,seq)
    for t,p in enumerate(xyz[1:],1):
        if seq[t-1]=='S':return dict(row,status='never_left'),None
        d,u=departure(p,rr)
        if d>1:break
    else:return dict(row,status='never_left'),None
    assert abs(d-project(p,rr)[0])<1e-5
    row.update(t=t,dt=d,st=u)
    for label,point in points.items():
        row[label]=route(w,ep,point,seq[:t])
        for name in ['node','cut','moves','goal_dist','node_error','heading_error']:
            row[label+'_'+name]=point.get(name)
    if row['early']!='ready' or row['late']!='ready':return dict(row,status='pair_failed'),None
    return dict(row,status='ready'),dict(eid=e,seed=100,scene=scene,group=group,t=t,original=text,points=points)


def main():
    import habitat_sim
    db,fg=source()
    entries=list(cohort())
    assert len(entries)==len({key(db[e]) for e,_,_ in entries})==len({e for e,_,_ in entries})==406
    w=Walker(ROOT)
    rows,cases=[],[]
    for e,g,path in sorted(entries,key=lambda x:(db[x[0]]['scene_id'],int(x[0]))):
        row,item=process(e,g,path,w,db[e],fg)
        rows.append(row)
        if item:cases.append(item)
    b=io.StringIO()
    writer=csv.DictWriter(b,list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    write(HERE/'selection.csv',b.getvalue())
    OUT.mkdir(parents=True,exist_ok=True)
    target=OUT/'cases.json'
    write(target,json.dumps(cases,ensure_ascii=False,allow_nan=False,indent=1)+'\n')
    print('groups',Counter((r['group'],r['status']) for r in rows))
    print('cases',len(cases),digest(target),Counter(r['status'] for r in rows))


if __name__=='__main__':main()
