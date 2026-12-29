"""Offline privileged intervention generator, with physical actions and no teleportation."""
import gzip
import csv
import json
import os
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
BASE=OUT.parent.parent/'evo_recovery_v001/run_20261218_native_repeat_01/round2'
ACT=('stop','forward','left','right')
CTRL=(None,'move_forward','turn_left','turn_right')


def project(p,route):
    import numpy as np
    v=np.diff(route,axis=0)
    sizes=np.linalg.norm(v,axis=1)
    f=np.clip(np.sum((p-route[:-1])*v,axis=1)/np.maximum(1e-9,sizes**2),0.,1.)
    ds=np.linalg.norm(p-route[:-1]-v*f[:,None],axis=1)
    j=ds.argmin()
    return float(ds[j]),float(sizes[:j].sum()+sizes[j]*f[j])


def at(route,s):
    import numpy as np
    arc=np.r_[0.,np.linalg.norm(np.diff(route,axis=0),axis=1).cumsum()]
    return np.array([np.interp(s,arc,col) for col in route.T],dtype=np.float32)


def generate(ep,nav):
    import numpy as np
    import habitat_sim as hs
    from habitat_sim.utils.common import quat_from_coeffs,quat_rotate_vector,quat_to_coeffs
    import math
    e=str(ep['episode_id'])
    source=BASE/f'episode-{e}'
    route=np.array(ep['reference_path'],dtype=np.float64)
    length=float(np.linalg.norm(np.diff(route,axis=0),axis=1).sum())
    item=dict(eid=e,scene=Path(ep['scene_id']).stem,text=ep['instruction']['instruction_text'],
              length=length,status='never_left')
    graph=hs.scene.SceneGraph()
    cfg=hs.agent.AgentConfiguration()
    for a,x in zip(CTRL[1:],(.25,15.,15.)): cfg.action_space[a].actuation.amount=x
    robot=hs.Agent(graph.get_root_node().create_child(),cfg)
    robot.controls.move_filter_fn=nav.try_step
    st=hs.AgentState()
    st.position=np.asarray(ep['start_position'],dtype=np.float32)
    st.rotation=quat_from_coeffs(np.asarray(ep['start_rotation']))
    robot.set_state(st)
    try:
        seq=[]
        with (source/'events.jsonl').open() as log:
            for line in log:
                r=json.loads(line)
                if r['kind']!='observation' or r['frame']==0: continue
                a=ACT.index(r['executed'])
                if not a: break
                robot.act(CTRL[a])
                seq.append(a)
                d,s=project(robot.get_state().position,route)
                if d>1.0: break
            else: return item
        if not seq or d<=1.0: return item
        t=len(seq)
        target=min(s+1.25,length)
        goal=nav.snap_point(at(route,target))
        item.update(t=t,dt=d,st=s,target=target,gt=goal.tolist())
        follower=hs.GreedyGeodesicFollower(nav,robot,.25)
        try:
            plan=follower.find_path(goal)
        except hs.errors.GreedyFollowerError:
            return dict(item,status='unreachable')
        if not plan or plan[-1] is not None: return dict(item,status='no_plan')
        for ctrl in plan[:-1]:
            robot.act(ctrl)
            seq.append(CTRL.index(ctrl))
        vec=at(route,target+.75)-at(route,target)
        if np.linalg.norm(vec[[0,2]])<.05: vec=at(route,target)-at(route,max(target-.75,0))
        def yaw(x): return math.atan2(-x[0],-x[2])
        direction=quat_rotate_vector(robot.get_state().rotation,np.array([0.,0.,-1.]))
        delta=(yaw(vec)-yaw(direction)+math.pi)%(2*math.pi)-math.pi
        n=round(delta/math.radians(15))
        for _ in range(abs(n)):
            a=2 if n>0 else 3
            robot.act(CTRL[a])
            seq.append(a)
        st=robot.get_state()
        dh,sh=project(st.position,route)
        final=quat_rotate_vector(st.rotation,np.array([0.,0.,-1.]))
        err=abs(math.degrees((yaw(vec)-yaw(final)+math.pi)%(2*math.pi)-math.pi))
        assert err<7.51
        path=hs.ShortestPath()
        path.requested_start=st.position
        path.requested_end=np.asarray(ep['goals'][0]['position'],dtype=np.float32)
        assert nav.find_path(path)
        item.update(h=len(seq),moves=len(seq)-t,actions=seq,xyz=st.position.tolist(),
                    rotation=quat_to_coeffs(st.rotation).tolist(),heading_error=err,dh=dh,sh=sh,
                    goal_dist=float(path.geodesic_distance))
        if len(seq)-t>64 or len(seq)>=500: return dict(item,status='budget')
        return dict(item,status='ready' if dh<=.5 else 'not_returned')
    finally:
        robot.close()


def main():
    from collections import Counter
    import habitat_sim as hs
    assets=Path(os.environ['VLN_RESOURCE_ROOT'])/'assets/StreamVLN'
    episodes=json.loads(gzip.open(assets/'opennav100/rand100.json.gz').read())['episodes']
    assert len(episodes)==len(set(str(x['episode_id']) for x in episodes))==100
    data=[]
    last=None
    for ep in sorted(episodes,key=lambda x:x['scene_id']):
        if last!=ep['scene_id']:
            nav=hs.PathFinder()
            last=ep['scene_id']
            assert nav.load_nav_mesh(str(ROOT/'backbone/streamvln/data/scene_datasets'/Path(last).with_suffix('.navmesh')))
        item=generate(ep,nav)
        data.append(item)
        print(item['eid'],item['status'],item.get('t'),item.get('h'),flush=True)
    with (OUT/'oracle.json').open('x') as f:
        json.dump(data,f,indent=1,allow_nan=False)
    with (HERE/'manifest.csv').open('x',newline='') as f:
        keys='eid scene status t dt st h moves dh sh length heading_error goal_dist'.split()
        w=csv.DictWriter(f,keys,extrasaction='ignore')
        w.writeheader();w.writerows(data)
    print(Counter(x['status'] for x in data),flush=True)


if __name__=='__main__': main()
