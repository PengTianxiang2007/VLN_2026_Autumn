"""Rasterize measured navigable space. Only real review boundaries and real actions are plotted."""
from source import *
import sys
sys.path.insert(0,str(ROOT))
from core.evo_recovery.m192_memory import history, junctions
import math,gzip,base64
import habitat_sim as hs
import numpy as np
from collections import Counter

def buildmesh(e):
    pf=hs.PathFinder()
    assert pf.load_nav_mesh(str(MESH/Path(e['scene_id']).with_suffix('.navmesh')))
    return pf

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

def loadcases():
    raw={str(e['episode_id']):e for e in json.load(gzip.open(ASSETS/'rand100.json.gz'))['episodes']}
    reference=json.load(gzip.open(ASSETS/'rand100_gt.json.gz'))
    last=None
    for row in select():
        i=row['episode'];ep=raw[i]
        assert Path(ep['scene_id']).stem==row['scene']
        if last!=ep['scene_id']:
            nav=buildmesh(ep);last=ep['scene_id']
        paths=read(DEST/'track'/(i+'.json'))
        ref=reference[i]['locations']
        assert np.linalg.norm(np.asarray(ep['start_position'])-ref[0])<.01
        mp,miss=topdown(ep,ref,paths,nav)
        d,b=pair(i)
        result=read(d/'result.json'); native=read(b/'result.json')
        assert ep['instruction']['instruction_text'].strip()==result['instruction'].strip()==native['instruction'].strip()
        mem=read(d/'memory.json')
        reviews=[e for e in events(d) if e['kind']=='review']
        timeline=history(mem)
        assert len(timeline)==len(reviews)
        assert all((r['end'],r['alarm'])==(ev['end'],ev['alarm']) for r,ev in zip(timeline,reviews))
        checks=[[r['start'],r['end'],int(r['alarm']),int(r['stop']),int(r['during_recovery'])] for r in reviews]
        changes=[];switches=[]
        observed={r['end']:r for r in reviews}
        external=set();originals={i:result['instruction']}
        standby=[]
        def cmd(actions):return ''.join(dict(forward='F',left='L',right='R',stop='X')[r] for r in actions)
        for j,doc in enumerate(result['decisions'],1):
            start=doc['effective_at'];end=doc['handoff_at'];action=doc['option'];key=f'{i}.{j}'
            assert observed[start]['alarm']
            if action=='A':
                standby.append(start)
                continue
            assert end==start+len(doc['moves'])
            switches.extend([(start,'takeover'),(end,'handoff')])
            originals[key]=doc['expert_input']['instruction']
            originals[key+'r']=doc['reason']
            moves=cmd([q['action'] for q in doc['moves']])
            external.update(range(start+1,end+1))
            assert moves==''.join(o[5] for o in mp['tracks'][0][start+1:end+1])
            changes.append(dict(id=key,a=start,b=end,kind='EC' if end>start else 'C',stop=observed[start]['stop'],
                                span=observed[start]['start'],before=cmd(doc['discarded']),after=cmd(doc['predicted_chunk']),
                                moves=moves,support=doc['support'],seconds=round(doc['control_seconds'],1)))
        assert switches==[(r['frame'],r['kind']) for r in mem['handoffs']]
        assert external=={k for k,o in enumerate(mp['tracks'][0]) if o[6]}
        assert len(external)==int(row['external']) and len(changes)==int(row['interventions'])
        payload=dict(id=i,scene=row['scene'],outcome=[int(row['after']),int(row['before'])],
                    spl=[float(row['spl']),float(row['base_spl'])],stop=[result['stop_reason'],native['stop_reason']],
                    steps=[result['steps'],native['steps']],motion=len(external),secs=float(row['first_control_to_score_s']),
                    forks=sorted({v['at'] for v in junctions(mem)}),checks=checks,events=changes,releases=standby,
                    map=mp,eng=originals)
        print(i,'layers',len(mp['grid']),'off-grid',miss,'of',sum(map(len,paths)),flush=True)
        yield payload,miss
if __name__=='__main__':
    data,miss=zip(*loadcases())
    assert sum(map(lambda x:len(x['events']),data))==81
    dump(DEST/'routes.json',data)
    dump(DEST/'english.json',{k:v for r in data for k,v in r['eng'].items()})
    print('miss count',sum(miss),'bytes',(DEST/'routes.json').stat().st_size)
