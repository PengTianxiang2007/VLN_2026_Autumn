"""Replay only Habitat-Sim movement controls, with the scene's collision filter, without a renderer."""
from source import *
import gzip,math
import numpy as np
import habitat_sim as hs
from habitat_sim.utils.common import quat_from_coeffs,quat_rotate_vector

ACT={'forward':'move_forward','left':'turn_left','right':'turn_right'}
def lattice(episode):
    path=MESH/Path(episode['scene_id']).with_suffix('.navmesh')
    pathfinder=hs.PathFinder()
    assert pathfinder.load_nav_mesh(str(path))
    return pathfinder

def distance(nav,a,b):
    path=hs.ShortestPath()
    path.requested_start=a
    path.requested_end=b
    assert nav.find_path(path),(a,b)
    return float(path.geodesic_distance)

def trajectory(nav,ep,d):
    # Habitat config is 0.25 m / 15 degrees with sliding enabled.
    graph=hs.scene.SceneGraph()
    cfg=hs.agent.AgentConfiguration()
    for action,amt in zip(ACT.values(),(.25,15.,15.)):
        cfg.action_space[action].actuation.amount=amt
    ag=hs.agent.Agent(graph.get_root_node().create_child(),cfg)
    ag.controls.move_filter_fn=nav.try_step
    state=hs.AgentState()
    state.position=np.asarray(ep['start_position'],dtype=np.float32)
    state.rotation=quat_from_coeffs(np.array(ep['start_rotation']))
    ag.set_state(state)
    assert len(ep['goals'])==1
    goal=np.asarray(ep['goals'][0]['position'],dtype=np.float32)
    out=[]
    length=0.
    last=None
    data=result(d)
    obs=[e for e in events(d) if e['kind']=='observation']
    assert len(obs)==data['steps']+1 and obs[0]['executed'] is None
    for j,e in enumerate(obs):
        assert j==e['frame']
        action=e['executed']
        if action=='stop':assert j==len(obs)-1
        hit=bool(ag.act(ACT[action])) if action in ACT else False
        st=ag.get_state()
        pos=st.position
        if "native_xyz" in e:assert math.dist(pos,e["native_xyz"])<.003
        direction=quat_rotate_vector(st.rotation,np.array([0.,0.,-1.]))
        yaw=math.atan2(direction[2],direction[0])
        moved=0. if last is None else float(np.linalg.norm(pos-last))
        length+=moved
        if action!='forward' and moved>=1e-4:print('snap',ep['episode_id'],j,action,moved)
        goal_dist=distance(nav,pos,goal) if last is None or moved>0 else out[-1]['dist']
        out.append(dict(xyz=pos.tolist(),yaw=yaw,dist=goal_dist,hit=hit,action=action,actor=e['actor'],path=length,move=moved))
        last=pos
    succ=int(obs[-1]['executed']=='stop' and out[-1]['dist']<3.)
    spl=succ*out[0]['dist']/max(out[0]['dist'],length)
    ag.close()
    return out,dict(success=succ,recorded=int(data['success']),spl=spl,recorded_spl=float(data['spl']),error=abs(spl-data['spl']),steps=len(out)-1,distance=out[-1]['dist'],length=length)

if __name__=='__main__':
    byid={str(e['episode_id']):e for e in json.load(gzip.open(ASSETS/'val_unseen_guide.json.gz'))['episodes']}
    folder=DEST/'track'
    folder.mkdir(exist_ok=True)
    audit={}
    last=None
    for row in select():
        i=row['episode']
        ep=byid[i]
        if last!=ep['scene_id']:
            nav=lattice(ep)
            last=ep['scene_id']
        tracks=[];report=[]
        for d in pair(i):
            path,a=trajectory(nav,ep,d)
            tracks.append(path);report.append(a)

        print('pose',i,[(r['success'],r['recorded'],round(r['error'],8),round(r['distance'],2)) for r in report],
              [(round(min(o['xyz'][1] for o in t),2),round(max(o['xyz'][1] for o in t),2)) for t in tracks],flush=True)
        dump(folder/(i+'.json'),tracks)
        audit[i]=report
    dump(DEST/'audit.json',audit)
    assert all(a['success']==a['recorded'] and a['error']<1e-5 for pair in audit.values() for a in pair)
