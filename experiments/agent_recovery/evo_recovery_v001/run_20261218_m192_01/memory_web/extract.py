"""Replay M192 state. Only this offline viewer sees navmesh, reference locations or evaluation."""
from candidates import *
from core.evo_recovery.m192_memory import junctions
import math,base64
import habitat_sim
import numpy as np

MESH=ROOT/'backbone/streamvln/data/scene_datasets/mp3d'
keys=(HERE/'cases.txt').read_text().split()
assert len(keys)==len(set(k.split('-')[1] for k in keys))==20
raw,scores=sources()
corpus={}
def string(t):
    if t: corpus.setdefault(t,len(corpus)+1)
def round3(x):return round(float(x),3)

def mapdata(sc,e,path):
    scene=sc['scene']
    nav=habitat_sim.PathFinder()
    assert nav.load_nav_mesh(str(MESH/scene/(scene+'.navmesh')))
    track=np.array([r['pose']['xyz'] for r in path])
    ref=np.asarray(e['reference_locations'])
    assert len(e['goals'])==1
    goal=np.array(e['goals'][0])
    all_points=np.concatenate((track,ref,[goal]))
    assert np.ptp(all_points[:,1])<0.5
    resolution=0.025
    grid=nav.get_topdown_view(resolution,float(np.median(track[:,1])),0.5)
    origin=np.asarray(nav.get_bounds()[0])[[0,2]]
    projected=(all_points[:,[0,2]]-origin)/resolution
    lo=np.floor(projected.min(0)).astype(int)-80
    hi=np.ceil(projected.max(0)).astype(int)+80
    sub=np.zeros((hi[1]-lo[1],hi[0]-lo[0]),dtype=bool)
    ll=np.maximum(lo,0)
    hh=np.minimum(hi,grid.shape[::-1])
    sub[ll[1]-lo[1]:hh[1]-lo[1],ll[0]-lo[0]:hh[0]-lo[0]]=grid[ll[1]:hh[1],ll[0]:hh[0]]
    def point(xyz):
        return [round3(v) for v in ((xyz[[0,2]]-origin)/resolution-lo)]
    def dist(pos):
        sp=habitat_sim.ShortestPath()
        sp.requested_start=pos.astype(np.float32)
        sp.requested_end=goal.astype(np.float32)
        assert nav.find_path(sp)
        return round3(sp.geodesic_distance)
    out=[]
    moved=0
    for i,(pos,r) in enumerate(zip(track,path)):
        x,y,z,w=r['pose']['quaternion_xyzw']
        direction=np.array([-2*(x*z+w*y),2*(x*x+y*y)-1])
        if i<len(track)-1 and path[i+1]['action_id']==1:
            step=(track[i+1]-pos)[[0,2]]
            if np.linalg.norm(step)>.15:
                assert step @ direction>0
                moved+=1
        out.append([*point(pos),round3(math.atan2(direction[1],direction[0])),
                    dist(pos),r['action_id'],int(bool(r.get('collided')))])
    assert moved and int(sc['success'])==int(out[-1][3]<3), (sc['episode'],out[-1][3],sc['success'])
    return dict(w=sub.shape[1],h=sub.shape[0],grid=base64.b64encode(np.packbits(sub).tobytes()).decode(),
                scale=resolution,track=out,ref=list(map(point,ref)),goal=point(goal))

def case(k):
    c,s,f,e,p,m,q=record(k,raw,scores)
    g=m['progress']
    string(g['instruction'])
    for t in g['goals']:string(t)
    rows=history(m);spatial={}
    for r in rows:
        assert max(r['views']+r.get('approach_views',[])+r['proof'])<=r['end']
        for fork in r['forks']:
            for x in fork['exits']:string(x)
            spatial[fork['at']]=fork
        string(r['fact'])
    assert list(spatial.values())==junctions(m) and rows[-1]['proof']==g['proof']
    assert rows[-1]['stop'] and int(s['actions'])==rows[-1]['end']==len(p)-2
    arrival=g['arrival']
    for name in ['goal','cue']:string(arrival.get(name))
    first=next((r['end'] for r in rows if r['alarm']),None)
    assert first==(int(s['first']) if s['first'] else None)
    top=mapdata(s,e,p[:-1])
    print(k,len(rows),len(spatial),len(p)-1,top['track'][-1][3],int(s['success']),int(s['alarm']),flush=True)
    return dict(key=k,expert='ASENA' if s['expert']=='asena' else 'StreamVLN',id=s['episode'],
                scene=s['scene'],success=bool(int(s['success'])),first=first,early=bool(int(s['early'])),calls=int(s['calls']),
                instruction=g['instruction'],tasks=g['goals'],arrival=arrival,rows=rows,map=top)

def summary(xs):
    groups=[]
    for expert in ['asena','streamvln',None]:
        ys=[x for x in xs if not expert or x['expert']==expert]
        groups.append([len(ys),sum(float(x['spl']) for x in ys)/len(ys),
             *[[len(z),sum(int(x['alarm']) for x in z),sum(int(x['early']) for x in z)]
               for z in ([x for x in ys if int(x['success'])==v] for v in (0,1))]])
    return groups
def dump(name,data):
    (DEST/name).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
if __name__=='__main__':
    full=list(csv.DictReader(open(OLD/'confirm_M192_scored.csv')))
    assert len(full)==len({x['key'] for x in full})==200 and all(x['group']=='open' and x['version']=='M192' for x in full)
    cases=[case(k) for k in keys]
    assert Counter(c['expert'] for c in cases)=={'ASENA':10,'StreamVLN':10}
    totals=summary(full)
    dump('data.json',dict(cases=cases,totals=totals))
    (DEST/'text.txt').write_text(''.join(f'{i} {txt}\n' for txt,i in corpus.items()))
    print(len(corpus),'strings',totals)

