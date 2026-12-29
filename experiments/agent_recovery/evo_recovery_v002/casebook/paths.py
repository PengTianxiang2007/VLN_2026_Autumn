"""Local offline replay. All geometry stays outside expert and control code."""
import csv
import gzip
import json
import math
import sys
from pathlib import Path
from argparse import ArgumentParser
from hashlib import sha256
from collections import Counter
import numpy as np
from PIL import Image
from habitat_sim.utils.common import quat_rotate_vector, quat_from_coeffs

HERE=Path(__file__).resolve().parent
X=HERE.parent
ROOT=X.parents[2]
Y=ROOT/'outputs'/X.relative_to(ROOT/'experiments')
sys.path.insert(0,str(X))
from geometry import Walker
from paired import read,project
def study(n):
    p,=X.glob('run_*_'+str(n)+'_*')
    return p

def get_episode(n,e):
    return read(Y/study(n).name/'open/episodes'/('episode-'+e)/'scored.json')

def old_item(s,tag):
    return s['outcomes'][s['aliases'].get(tag,tag)]

def official(n):
    return {x['eid']:x for x in csv.DictReader((study(n)/'paired.csv').read_text().splitlines())
            if x['block']=='open'}

def orientation(task,actions):
    x,_,z=quat_rotate_vector(quat_from_coeffs(np.asarray(task['start_rotation'])),np.array([0.,0.,-1.]))
    angle=math.atan2(z,x)+math.radians(15*(actions.count('R')-actions.count('L')))
    return [math.cos(angle),math.sin(angle)]

def sample_mask(nav,xyz,base,dest):
    # The navmesh slice is background context only. Omit it on multilevel tasks.
    pts=xyz[:,[0,2]]
    span=np.ptp(pts,axis=0)
    mid=(pts.min(axis=0)+pts.max(axis=0))*.5
    side=max(5.,span.max()*1.17+1.15)
    box=[mid[0]-side/2,mid[1]-side/2,side]
    multiple=np.ptp(xyz[:,1])>.55
    if not multiple:
        res=side/640
        lo,_=nav.get_bounds()
        occ=nav.get_topdown_view(res,float(base),.24)
        xi,zi=np.round((np.asarray(box[:2])-lo[[0,2]])/res).astype(int)
        box[:2]=(lo[[0,2]]+np.array([xi,zi])*res).tolist()
        mask=np.full((640,640),232,dtype='uint8')
        roi=occ[max(0,zi):zi+640,max(0,xi):xi+640]
        i,j=max(0,-zi),max(0,-xi)
        mask[i:i+roi.shape[0],j:j+roi.shape[1]]=np.where(roi,255,232)
        Image.fromarray(mask).save(dest)
    return list(map(float,box)),bool(multiple)

def markers(road,loc,w):
    d,s=project(loc,road)
    return dict(route=d,arc=s,goal=w.geodesic(loc))

def compact(x):
    return np.round(np.asarray(x,dtype=float),4).tolist()

def build(w,task,e,old,refs,translation,out,preview):
    sub=get_episode(36,e)
    baseline=old_item(sub,'native')
    if preview:
        s=sub
        y=old_item(sub,'ninety')
        h=y['handback'] if s['alarm'] else s['t']
        plan=y['actions'][s['t']:h]
        selected='H' if plan else 'D' if s['alarm'] else 'A'
        ang=(plan.split('F')[-1].count('R')-plan.split('F')[-1].count('L'))*15
        beta=abs((ang+180)%360-180) if plan else None
        variants={'A':baseline}
        if s['alarm']:variants[selected]=y
        seconds=float(old['prefix_seconds'])+float(old['ninety_elapsed'] or 0)
    else:
        s=get_episode(55,e)
        y=s['live']
        h=y['handback'] if s['alarm'] else s['t']
        plan=s['plan']
        selected=('C' if y['selected']=='original' else 'H') if plan else 'D' if s['alarm'] else 'A'
        beta=y.get('angle') if plan else None
        variants={'A':baseline}
        if s['alarm']:variants[selected]=y
        if plan:
            for k,role in [('history','H'),('repeat','R'),('original','C')]:
                if role!=selected:variants[role]=s['controls'][k]
                v=variants[role]
                assert v['start_hash']==y['start_hash'] and (v['depth'],v['rgb'])==(y['depth'],y['rgb'])
                assert v['slots']==([] if role=='C' else [j*h//8 for j in range(8)])
                assert v['source_frames']==([h]*8 if role=='R' else v['slots'])
        for k,q in list(variants.items())+[('L',y)]:
            prefix=dict(A='native',C='original',H='history',R='repeat',D='live',L='live')[k]
            assert int(refs[prefix])==q['success'] and float(refs[prefix+'_spl'])==q['spl']
        seconds=s['elapsed']
    road=np.array(task['reference_path'])
    alarm=s['alarm']
    assert s['instruction']==task['instruction']['instruction_text'] and s['seed']==sub['seed']==100
    t=s['t']
    assert len(s['prefix_actions'])==t and len(plan)==h-t
    aligned=baseline['actions'][:t]==s['prefix_actions'] and sub['t']==t
    if not alarm and baseline['actions']!=y['actions']:
        selected='N'
        variants[selected]=y
    metrics={}
    positions=[]
    archives={}
    for label,q in variants.items():
        seq=q['actions']
        if seq not in archives:
            xyz=np.asarray(w.replay(task,seq,q))
            archives[seq]=xyz
        xyz=archives[seq]
        if label!='A':assert seq[:h]==s['prefix_actions']+plan
        positions.append(xyz)
        metrics[label]=dict(success=q['success'],spl=q['spl'],steps=len(seq),actions=seq,
              goal=w.geodesic(xyz[-1]),stop=seq.endswith('S'),xyz=compact(xyz),
              seconds=(None if label=='A' else float(q.get('elapsed',0))),
              slots=q.get('slots',[]),source=q.get('source_frames',[]))
    loc=archives[y['actions']]
    goal=w.goal
    box,multiple=sample_mask(w.nav,np.vstack([road,goal,*positions]),loc[h,1],out/(e+'.png'))
    stats=[project(z,road) for z in loc]
    dev=[i for i,(d,k) in enumerate(stats) if d>1]
    move=[(i,q['risk']) for i,q in enumerate(s['checks']) if q['risk']>2.54]
    assert bool(move)==alarm and len(move)<=1
    if alarm:assert s['checks'][-1]['t']==t
    assert s['instruction']==sub['instruction']
    return dict(eid=e,scene=baseline['scene'],seed=100,game=s['instruction'].strip(),
        zh=translation,box=box,multiple=multiple,ref=compact(road),goal=compact(goal),
        t=t,h=h,b=s['b'],yaw=orientation(task,y['actions'][:h]),beta=beta,alarm=alarm,plan=plan,
        aligned=aligned,checks=[(q['t'],q['score'],q['risk']) for q in s['checks']],
        at=markers(road,loc[t],w),after=markers(road,loc[h],w),
        deviations=compact([d for d,_ in stats]),progress=compact([k for _,k in stats]),
        minimum=min(w.geodesic(q) for q in loc),first_off=dev[0] if dev else None,
        diff=int(y['success'])-int(baseline['success']),selected=selected,variants=metrics,
        takeover=(float(old['ninety_elapsed']) if alarm else None) if preview else s['takeover_seconds'],
        seconds=seconds,monitor=s['monitor_seconds'],distinct=len(archives),span=float(np.ptp(loc[:,1])))

def main():
    ap=ArgumentParser()
    ap.add_argument('--preview',action='store_true')
    args=ap.parse_args()
    old=official(36)
    refs={}
    if not args.preview:
        assert (study(60)/'decisions.json').is_file() and (study(55)/'summary.json').is_file()
        refs=official(55)
        assert set(old)==set(refs)
        with (X/'analysis/beyond.csv').open() as f:
            follow={(v['eid'],v['role']):v for v in csv.DictReader(f) if v['block']=='open'}
        assert len(follow)==3*sum(int(v['eligible']) for v in refs.values())
    out=Y/'casebook'/('preview' if args.preview else 'atlas')
    out.mkdir(parents=True,exist_ok=True)
    lang=dict(row.split(' ',1) for row in (HERE/'zh.txt').read_text().splitlines())
    assert set(lang)==set(old) and len(lang)==100
    fn=ROOT.parents[2]/'resources/assets/StreamVLN/r2r/val_unseen/val_unseen.json.gz'
    tasks={str(v['episode_id']):v for v in json.load(gzip.open(fn))['episodes']}
    w=Walker(ROOT)
    records=[]
    for i,e in enumerate(sorted(old,key=int)):
        rec=build(w,tasks[e],e,old[e],refs.get(e),lang[e],out,args.preview)
        if not args.preview and int(refs[e]['eligible']):
            chosen=follow[e,rec['selected']]
            assert chosen['selected']=='1' and int(chosen['success'])==rec['variants'][rec['selected']]['success']
            rec['follow']={k:(float(chosen[k]) if chosen[k] else None) for k in ['backlog','furthest','marker']}
            for arm in 'CHR':
                v=follow[e,arm]
                assert int(v['success'])==rec['variants'][arm]['success'] and float(v['spl'])==rec['variants'][arm]['spl']
                rec['follow'][arm]={k:(int(v[k]) if v[k] else None)
                     for k in ('local16','new16','new32','mark32','new_at')}
        records.append(rec)
        if i%20==19:print('verified',i+1)
    file=out/'paths.json'
    file.write_text(json.dumps(records,ensure_ascii=False,allow_nan=False))
    print('selected',Counter(v['selected'] for v in records),'matched',sum(v['aligned'] for v in records))
    print('endpoints',sum(len(r['variants']) for r in records),'distinct',sum(r['distinct'] for r in records),
          'multi',sum(r['multiple'] for r in records),'digest',sha256(file.read_bytes()).hexdigest())
if __name__=='__main__':main()
