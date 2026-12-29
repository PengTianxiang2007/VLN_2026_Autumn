"""Render a visual audit of two already evaluated cases. No model, no new actions."""
import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys

X=Path(__file__).resolve().parents[1]
ROOT=X.parents[2]
Y=ROOT/'outputs'/X.relative_to(ROOT/'experiments')
sys.path[:0]=[str(ROOT),str(X)]
from core.evo_recovery.habitat import World,cohort
from core.evo_recovery.service import reserve
from scripts.evo_workers import enter,save,digest,utc
from paired import read,project
from core.paths import resource_root


def stamp(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


def record(w,actions,task,ref,target,t,h,interruption=None):
    """Store RGB without annotations, with a matching action-clock record."""
    import numpy as np
    from habitat_sim.utils.common import quat_rotate_vector
    w.reset()
    assert w.instruction==task['instruction']['instruction_text']
    img=np.asarray(w.image())
    raw=np.lib.format.open_memmap(target,mode='w+',dtype='uint8',shape=(len(actions)+1,*img.shape))
    prefix=hashlib.sha256()
    frames=[]
    for i in range(len(actions)+1):
        obs=w.image()
        if not i:a=255
        else:a=actions[i-1]
        raw[i]=np.asarray(obs)
        prefix.update(bytes([a]))
        prefix.update(obs.tobytes())
        state=w.env.sim.get_agent_state()
        xyz=state.position.tolist()
        view=quat_rotate_vector(state.rotation,np.array([0.,0.,-1.])).tolist()
        goal=float(w.env.get_metrics()['distance_to_goal'])
        distance,arc=project(xyz,task['reference_path'])
        frames.append(dict(i=i,xyz=xyz,direction=view,goal=goal,distance=distance,arc=arc,
                           action='SFLR'[a] if i else '',rgb=stamp(obs)))
        if interruption:
            if i==t:assert prefix.hexdigest()==interruption['prefix']
            if i==h:
                expected=interruption['return_state']
                assert prefix.hexdigest()==expected['prefix'] and stamp(w.obs['depth'])==expected['depth']
        else:
            assert math.dist(xyz,ref['xyz'][i])<1e-5
            if i in ref['slots']:assert stamp(obs)==ref['hashes'][ref['slots'].index(i)]
            if i==h:
                assert stamp(obs)==ref['point']['rgb'] and stamp(w.obs['depth'])==ref['point']['depth']
        if i==len(actions):break
        assert not w.done
        w.step(actions[i])
    raw.flush()
    del raw
    score=w.score()
    assert w.done and score['success']==ref['success'] and abs(score['spl']-ref['spl'])<1e-6
    return dict(score,steps=len(actions),frames=frames,actions=''.join('SFLR'[a] for a in actions))


def generate(w,ep,root):
    eid=str(ep['episode_id'])
    out=dict(instruction=w.instruction.strip(),seed=100,reference=ep['reference_path'],
             goal=ep['goals'][0]['position'],arms={})
    if eid=='498':
        path=Y/'run_20261226_12_resume/first/episode-498/scored.json'
        src=read(path)
        assert src['seed']==100 and src['choice']=='D' and src['steps']==32 and src['anchor']['frame']==4
        t,h=32,84
        out.update(t=t,h=h,b=4,source=digest(path))
        for key in ('P','H'):
            ref=src['outcomes'][key]
            assert ref['handback']==h and ref['moves']==52
            actions=['SFLR'.index(a) for a in ref['actions']]
            out['arms'][key]=record(w,actions,ep,ref,root/(key+'.npy'),t,h,src)
        left,right=out['arms'].values()
        assert left['frames'][:h+1]==right['frames'][:h+1]
        assert abs(left['frames'][-1]['goal']-4.888)<.001 and abs(right['frames'][-1]['goal']-1.263)<.001
    else:
        assert eid=='1136'
        source=Y/'run_20261226_13_heading'
        assert digest(source/'heading.json')==read(X/source.name/'selection.json')['sha256']
        r=next(v for v in read(source/'heading.json') if v['eid']==eid)
        t,h=13,40
        assert (r['t'],r['h'],r['side'])==(13,34,2)
        out.update(t=t,h=h,b=34,source=digest(source/'heading.json'))
        proof=read(X/'figures/resume1136.json')
        for state in ('aligned','side'):
            for kind in ('original','history'):
                key=state+'_'+kind
                ref=read(source/'episodes/episode-1136'/(key+'.json'))
                seq=r['actions']+[2]*3+[2 if state=='side' else 3]*3+ref['actions']
                rec=record(w,seq,ep,ref,root/(key+'.npy'),t,h)
                assert abs(rec['frames'][-1]['goal']-proof['arms'][key]['distance'])<.001
                out['arms'][key]=rec
            left,right=(out['arms'][state+'_'+kind] for kind in ('original','history'))
            assert left['frames'][:h+1]==right['frames'][:h+1]
    return out


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',required=True,type=int)
    p.add_argument('--scratch',required=True,type=Path)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln',benchmark='r2r',seed=100,budget=500,ids=['498','1136'])
    args=p.parse_args()
    assert args.scratch.is_absolute()
    enter(X/'figures/replay_cases.py',args)
    source=resource_root()/'assets/StreamVLN/r2r/val_unseen/val_unseen.json.gz'
    with gzip.open(source) as f:db={str(q['episode_id']):q for q in json.load(f)['episodes']}
    args.scratch.mkdir(parents=True,exist_ok=True,mode=0o700)
    manifest=dict(utc=utc(),gpu=args.gpu,cases={},script=digest(X/'figures/replay_cases.py'))
    # RGB replay needs only a Habitat rendering context, without either inference model.
    with reserve(args.gpu,8000):
        import habitat
        cfg,ds=cohort(args)
        with habitat.Env(config=cfg,dataset=ds) as env:
            for a in ds.episodes:
                eid=str(a.episode_id)
                w=World(env,a,100)
                manifest['cases'][eid]=q=generate(w,db[eid],args.scratch)
                print(eid,'verified',[(a,x['steps'],x['success']) for a,x in q['arms'].items()],flush=True)
    manifest['finished']=utc()
    save(args.scratch/'camera.json',manifest)
    save(Y/'figures/camera.json',manifest)


if __name__=='__main__':main()
