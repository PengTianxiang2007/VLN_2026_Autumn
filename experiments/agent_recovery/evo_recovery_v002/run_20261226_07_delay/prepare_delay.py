"""One identical physical trajectory, with either 0 or 16 further steps visible to the paused expert."""
from collections import Counter
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
BASE=OUT.parent.parent/'evo_recovery_v001/run_20261218_native_repeat_01/round2'
SOURCE=OUT.parent/'run_20261226_03_oracle/matched.json'
sys.path.insert(0,str(HERE.parent))
from geometry import Walker
from paired import read,project,table
NAMES=('stop','forward','left','right')
ACT=(None,'move_forward','turn_left','turn_right')


def delay(world,r,task):
    import numpy as np
    import habitat_sim as hs
    from habitat_sim.utils.common import quat_from_coeffs,quat_to_coeffs,quat_rotate_vector
    eid=r['eid']; t=r['t']; late=t+16
    row=dict(eid=eid,scene=r['scene'],early=t,late=late,changed_block=int(t//32!=late//32))
    if r['goal_dist']<3:return dict(row,status='old_terminal'),None
    log=BASE/f'episode-{eid}/events.jsonl'
    plans=[]
    with log.open() as f:
        for line in f:
            e=json.loads(line)
            if e['kind']!='proposal':continue
            assert len(plans)==e['frame']
            plans.append(e['plan']['actions'])
            if e['frame']==late:break
    if len(plans)<=late:return dict(row,status='short'),None
    assert plans[t]==r['discarded']
    seq=[NAMES.index(a[0]) for a in plans[:late]]
    assert all(seq) and seq[:t]==r['actions'][:t]
    path=task['reference_path']
    world.create(task)
    robot=world.robot
    try:
        for move in seq:robot.act(ACT[move])
        at=robot.get_state().position
        dl,sl=project(at,path)
        row.update(dl=dl,sl=sl,goal_late=world.geodesic(at),pending_stop=int(plans[late][0]=='stop'))
        goal=world.nav.snap_point(np.asarray(r['gt'],dtype=np.float32))
        follower=hs.GreedyGeodesicFollower(world.nav,robot,.25)
        try:more=follower.find_path(goal)
        except hs.errors.GreedyFollowerError:return dict(row,status='unreachable'),None
        if not more or more[-1] is not None:return dict(row,status='no_plan'),None
        for move in more[:-1]:
            robot.act(move)
            seq.append(ACT.index(move))
        def yaw(rot):
            q=quat_rotate_vector(rot,np.array([0.,0.,-1.]))
            return math.atan2(-q[0],-q[2])
        heading=yaw(quat_from_coeffs(np.asarray(r['rotation'])))
        diff=lambda v:(heading-yaw(v)+math.pi)%(2*math.pi)-math.pi
        n=round(diff(robot.get_state().rotation)/math.radians(15))
        for _ in range(abs(n)):
            a=2 if n>0 else 3
            robot.act(ACT[a]);seq.append(a)
        st=robot.get_state()
        dh,sh=project(st.position,path)
        gh=world.geodesic(st.position)
        err=abs(math.degrees(diff(st.rotation)))
        assert err<.1
        row.update(h=len(seq),moves=len(seq)-late,dh=dh,sh=sh,goal_dist=gh,
                   heading_error=err,offset_previous=math.dist(st.position,r['xyz']))
        if len(seq)>=500 or len(seq)-late>64:return dict(row,status='budget'),None
        if len(seq)==late:return dict(row,status='no_correction'),None
        if dh>.5:return dict(row,status='not_returned'),None
        if gh<3:return dict(row,status='terminal'),None
        row.update(status='ready')
        return row,dict(row,original=r['original'],actions=seq,xyz=st.position.tolist(),
                        rotation=quat_to_coeffs(st.rotation).tolist(),discarded={'early':plans[t],'late':plans[late]})
    finally:robot.close()


def main():
    assets=Path(os.environ.get('VLN_RESOURCE_ROOT',ROOT.parents[2]/'resources'))/'assets/StreamVLN'
    tasks={str(x['episode_id']):x for x in json.load(gzip.open(assets/'opennav100/rand100.json.gz'))['episodes']}
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()=='1993741c6a0a24678677e77007a071c819e0a6f3e275dc130e774ba7063f2f1e'
    world=Walker(ROOT)
    rows=[];items=[]
    for r in read(SOURCE):
        row,v=delay(world,r,tasks[r['eid']])
        rows.append(row)
        if v:items.append(v)
    payload=json.dumps(items,indent=1,ensure_ascii=False)+'\n'
    with (OUT/'delayed.json').open('x') as f:f.write(payload)
    table(HERE/'manifest.csv',rows)
    print(Counter(x['status'] for x in rows),sum(x['dl']>1 for x in items),len(items),
          hashlib.sha256(payload.encode()).hexdigest())


if __name__=='__main__':main()
