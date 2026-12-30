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

def trajectory(nav,ep,obs,data):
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

import base64
def encode(grid):
    # Each line contains disjoint [left,right) runs in the exact sampled raster.
    extended=np.pad(grid,((0,0),(1,1)),constant_values=False)
    y,x=np.nonzero(extended[:,1:]!=extended[:,:-1])
    assert len(x)%2==0 and np.array_equal(y[::2],y[1::2])
    a=np.stack([y[::2],x[::2],x[1::2]],axis=1).astype('<u2')
    return base64.b64encode(a.tobytes()).decode()

def topdown(e,ref,paths,nav):
    res=.025
    goal=e['goals'][0]['position']
    allp=np.array([o['xyz'] for t in paths for o in t]+ref+[goal])
    origin=np.array(nav.get_bounds()[0])[[0,2]]
    projected=(allp[:,[0,2]]-origin)/res
    pad=math.ceil(3.8/res)
    lo=np.floor(projected.min(0)).astype(int)-pad
    hi=np.ceil(projected.max(0)).astype(int)+pad
    width,height=map(int,hi-lo)
    y0,y1=allp[:,1].min(),allp[:,1].max()
    levels=1 if y1-y0<1.35 else 2
    cut=(y0+y1)/2
    def level(y):
        return int(levels>1 and y>cut)
    def pt(xyz):
        xy=(np.array(xyz)[[0,2]]-origin)/res-lo
        return [round(float(xy[0]),2),round(float(xy[1]),2),level(xyz[1])]
    layers=[]
    for idx in range(levels):
        ymin=y0 if idx==0 else cut
        ymax=y1 if idx==levels-1 else cut
        result=np.zeros((height,width),dtype=np.bool_)
        # Overlapping horizontal slices retain ramps and traversed stair treads.
        n=max(1,math.ceil((ymax-ymin)/.65))
        for j in range(n):
            h=float(ymin+(j+.5)*(ymax-ymin)/n)
            grid=nav.get_topdown_view(res,h,.58)
            lower=np.maximum(lo,0)
            upper=np.minimum(hi,grid.shape[::-1])
            result[lower[1]-lo[1]:upper[1]-lo[1],lower[0]-lo[0]:upper[0]-lo[0]]|=grid[lower[1]:upper[1],lower[0]:upper[0]]
        assert result.any()
        layers.append(result)
    tracks=[]; miss=0
    for path in paths:
        track=[]
        for o in path:
            x,y,k=pt(o['xyz'])
            xx,yy=round(x),round(y)
            if not layers[k][yy-3:yy+4,xx-3:xx+4].any():miss+=1
            track.append([x,y,k,round(o['yaw'],5),round(o['dist'],3),{None:'S','forward':'F','left':'L','right':'R','stop':'X'}[o['action']],
                      int(o['actor']=='external'),int(o['hit']),round(o['path'],3),round(o['xyz'][1]-allp[0,1],2)])
        tracks.append(track)
    return dict(w=width,h=height,scale=res,grid=[encode(grid) for grid in layers],goal=pt(goal),reference=[pt(x) for x in ref],tracks=tracks,
                bounds=[round(float(q),2) for q in [*projected.min(0)-lo,*projected.max(0)-lo]]),miss

def dataset(part):
    path=ASSETS/('rxr/val_unseen/val_unseen_guide' if part=='r' else 'opennav100/rand100')
    with gzip.open(str(path)+'.json.gz') as f:
        records={str(e['episode_id']):e for e in json.load(f)['episodes']}
    with gzip.open(str(path)+'_gt.json.gz') as f:refs=json.load(f)
    return records,refs

def generate(r,ep,ref,nav):
    i=r['episode']
    d=RUN/r['group']/'episodes'/i/r['attempt']
    cur=read(d/'result.json')
    assert cur['scene']==Path(ep['scene_id']).stem and str(cur['episode_id'])==i and cur['seed']==100
    assert int(cur['success'])==int(r['success']) and abs(cur['spl']-float(r['spl']))<1e-6
    assert ep['instruction']['instruction_text'].split()==cur['instruction'].split()
    assert math.dist(ep['start_position'],ref[0])<.01
    baseline=original(r,cur)
    native_data=dict(steps=len(baseline)-1,success=int(r['before']),spl=float(r['base_spl']))
    paths,reports=zip(trajectory(nav,ep,observed(d),cur),trajectory(nav,ep,baseline,native_data))
    assert all(a['success']==a['recorded'] and a['error']<1e-5 for a in reports),reports
    mp,miss=topdown(ep,ref,paths,nav)
    mem=read(d/'memory.json')['spatiotemporal']
    checks=[[t['start'],t['end'],int(t['alarm']),int(t['stop']),int(t['during_recovery'])] for t in mem]
    forks=sorted({f['at'] for t in mem for f in t['forks']})
    assert all(0<=f<=cur['steps'] for f in forks)
    changes=[];standby=[];external=set()
    for e in cur['decisions']:
        seen,a=e['observed_at'],e['effective_at']
        if e['option']=='A':
            standby.append([seen,a])
            continue
        choice=e['choice'];b=e['handoff_at']
        assert 0<=seen<=a<=choice['frame']<=b<=cur['steps']
        assert [o['action'] for o in e['moves']]==[o['action'] for o in paths[0][a+1:b+1]]
        assert choice['fork_frame']<len(paths[0])
        external.update(range(a+1,b+1))
        changes.append(dict(a=a,b=b,seen=seen,choice=choice['frame'],fork=choice['fork_frame'],kind=e['strategy']))
    assert external=={j for j,o in enumerate(paths[0]) if o['actor']=='external'}
    assert len(external)==int(r['moves']) and len(changes)==int(r['takeovers'])
    payload=dict(uid=r['uid'],id=i,scene=cur['scene'],outcome=[int(r['success']),int(r['before'])],
                 spl=[float(r['spl']),float(r['base_spl'])],steps=[len(p)-1 for p in paths],
                 motion=len(external),forks=forks,checks=checks,events=changes,releases=standby,map=mp)
    return payload,dict(scores=reports,off_grid=miss)

if __name__=='__main__':
    import traceback
    folder=DEST/'routes';folder.mkdir(exist_ok=True,parents=True)
    data={k:dataset(k) for k in 'or'}
    def lookup(r):
        ep,refs=data[r['uid'][1]]
        return ep[r['episode']],refs[r['episode']]['locations']
    from multiprocessing import get_context
    def one_scene(rows):
        nav=lattice(lookup(rows[0])[0]);result={}
        for r in rows:
            uid=r['uid'];ep,ref=lookup(r)
            try:
                payload,check=generate(r,ep,ref,nav)
                result[uid]=check;dump(folder/(uid+'.json'),payload)
                print('ok',uid,check['off_grid'],len(payload['map']['grid']))
            except Exception:
                print('ERROR',uid,traceback.format_exc(),flush=True)
        return result
    groups={}; audit={}
    for row in select():groups.setdefault(lookup(row)[0]['scene_id'],[]).append(row)
    with get_context('fork').Pool(10) as pool:
        for result in pool.imap_unordered(one_scene,sorted(groups.values(),key=len,reverse=True)):
            audit.update(result)
    dump(DEST/'audit.json',audit)
    print('built',len(audit),'errors',[r['uid'] for r in select() if r['uid'] not in audit])
    assert len(audit)==200
