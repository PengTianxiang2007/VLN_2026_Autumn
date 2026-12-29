"""RGB-only ASENA diagnostic. No reference fields are passed to a predictor."""
import argparse
import contextlib
import hashlib
import json
import math
import os
from pathlib import Path
from types import SimpleNamespace
import time
import sys
from prepare_asena import HERE,ROOT,OUT,BASE,REF
sys.path.insert(0,str(ROOT))
from paired import read
from scripts.evo_workers import enter, freeze, digest, claim, save, utc, reserve, cohort, Experts, World
from core.paths import resource_root
from scripts.evo_replay import ACTIONS

EXPECTED='d542402f3286b082b54f26774a39462c9c5a7e24be8a91cbc6804f6643eafa34'
ARMS=('original','residual','history','repeat','reverse','stale')


def sources(slots,h,arm):
    """Use a new view of the inputs. Never permute the stored frames themselves."""
    old=[i for i in slots if i<h]
    if arm=='reverse':return old[::-1]+slots[len(old):]
    if arm=='repeat':return [h]*len(old)+slots[len(old):]
    assert arm=='history'
    return slots[:]


class InputViews:
    def __init__(self,model,h,arm):
        self.model,self.h,self.arm=model,h,arm
        self.trace=[]

    def predict(self,frames,instruction):
        from asena_vln.prompt import history_frames
        slots=history_frames(len(frames)-1)
        src=sources(slots,self.h,self.arm)
        views=frames[:]
        for i,j in zip(slots,src):views[i]=frames[j]
        result=self.model.predict(views,instruction)
        assert slots==result.frame_ids and src[-1]==slots[-1]==len(frames)-1
        self.trace.append(dict(slots=slots,sources=src))
        return result


@contextlib.contextmanager
def asena(args,ids):
    # The official ASENAVLN wrapper owns a nested torch module.
    cfg=SimpleNamespace(benchmark='opennav100',expert='asenavln',ids=ids,seed=100,budget=500)
    progress=OUT/f'worker-{args.gpu}-{os.getpid()}.json'
    info=dict(gpu=args.gpu,pid=os.getpid(),started=utc(),expert=cfg.expert)
    def update(phase,**extra):
        save(progress,dict(info,utc=utc(),phase=phase,**extra))
    with reserve(args.gpu,18000):
        update('loading')
        try:
            import habitat
            import torch
            config,ds=cohort(cfg)
            lookup={str(ep.episode_id):ep for ep in ds.episodes}
            expert=Experts(cfg.expert,100)
            model=expert.policy.model.model
            model.requires_grad_(False)
            devices={str(p.device) for p in model.parameters()}
            assert devices=={'cuda:0'} and not model.training and not any(p.requires_grad for p in model.parameters())
            info.update(devices=sorted(devices),parameters=sum(p.numel() for p in model.parameters()),
                        uuid=os.environ['CUDA_VISIBLE_DEVICES'])
            with habitat.Env(config=config,dataset=ds) as env:
                expert.env=env
                yield lambda eid:World(env,lookup[eid],100),expert,update
        except BaseException as exc:
            update('interrupted',error=repr(exc)[:400])
            raise
        else:update('completed',peak_mib=round(torch.cuda.max_memory_allocated()/2**20))


def run_arm(world,expert,r,arm):
    from habitat_sim.utils.common import quat_to_coeffs
    from PIL import Image
    start=time.perf_counter()
    world.reset()
    assert world.instruction==r['original']
    h,t=r['h'],r['t']
    pos=lambda:world.env.sim.get_agent_state().position.tolist()
    xyz=[pos()]
    assert h==len(r['actions']) and 0<=t<h<500
    session=None
    views=None
    hist=[]
    old_rgb=None
    try:
        if arm=='stale':session=expert.open(r['original'],[],None)
        for i,a in enumerate(r['actions']):
            if arm in ('history','repeat','reverse'):hist.append(world.image())
            if arm=='original' and i==t:
                with Image.open(BASE/f"episode-{r['eid']}/rgb/{t:04d}.png") as image:
                    old_rgb=world.image().tobytes()==image.convert('RGB').tobytes()
            if arm=='stale' and i<=t:
                plan=session.propose(world.obs,i)
                got=plan['actions']
                if (i<t and ACTIONS.index(got[0])!=a) or (i==t and got!=r['discarded']):
                    return dict(ineligible=dict(frame=i,expected=[ACTIONS[a]] if i<t else r['discarded'],proposed=got))
            assert 1<=a<=3
            world.step(a)
            xyz.append(pos())
            assert not world.done
        rot=quat_to_coeffs(world.env.sim.get_agent_state().rotation).tolist()
        assert math.dist(xyz[-1],r['xyz'])<.002 and min(math.dist(rot,r['rotation']),math.dist(rot,[-v for v in r['rotation']]))<.0001
        goal=float(world.env.get_metrics()['distance_to_goal'])
        assert abs(goal-r['goal_dist'])<.01
        state=dict(xyz=xyz[-1],xyzw=rot,goal_dist=goal,rgb=hashlib.sha256(world.image().tobytes()).hexdigest())
        if arm!='stale':
            session=expert.open(r['residual'] if arm=='residual' else r['original'],[],None)
            if hist:
                assert len(hist)==h
                session.ids=list(range(h))
                session.agent.frames=hist
                views=InputViews(session.agent.model,h,arm)
                session.agent.model=views
            plan=session.propose(world.obs,h)
        initial=plan['actions'][:]
        actions=[]
        while not world.done:
            a=ACTIONS.index(plan['actions'][0])
            actions.append(a)
            world.step(a)
            xyz.append(pos())
            if not world.done:plan=session.propose(world.obs,h+len(actions))
        assert h+len(actions)<=500
        return dict(world.score(),label=arm,point=state,xyz=xyz,initial=initial,actions=actions,
                    inputs=views.trace if views else [],old_rgb=old_rgb,elapsed=time.perf_counter()-start)
    finally:
        if session is not None:session.close()


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--gpu',required=True,type=int)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='asenavln')
    args=p.parse_args()
    enter(HERE/'run.py',args)
    assert digest(OUT/'matched.json')==EXPECTED
    data=read(OUT/'matched.json')
    assert len(data)==34==len({r['eid'] for r in data})
    upstream=resource_root()/'software/asena/upstream/asena_vln'
    assert (upstream/'prompt.py').is_file()
    files=[HERE/x for x in ['run.py','prepare_asena.py','manifest.csv','start.sh']]
    files+=[HERE.parent/'paired.py',HERE.parent/REF/'prepare.py',ROOT/'scripts/evo_replay.py']
    files+=[ROOT/'backbone/asenavln'/x for x in ['rsi.py','evaluation.py','vlnverse/adapter.py']]
    freeze(OUT,files,dict(seed=100,budget=500,matched=EXPECTED,arms=list(ARMS),expert=args.expert,
            upstream={f.name:digest(f) for f in sorted(upstream.glob('*.py'))},
            spans=digest(OUT.parent/REF/'spans.json'),benchmark='opennav100'))
    with asena(args,[r['eid'] for r in data]) as (make_world,expert,update):
        for r in data:
            eid=r['eid']
            folder=OUT/'episodes'/('episode-'+eid)
            with claim(folder) as ok:
                if not ok:continue
                trials={}
                alias={}
                for arm in ARMS:
                    if arm=='residual' and r[arm]==r['original']:
                        alias[arm]='original'
                        trials[arm]=trials['original']
                        continue
                    path=folder/(arm+'.json')
                    if not path.exists():
                        update('running',episode=eid,arm=arm)
                        trial=run_arm(make_world(eid),expert,r,arm)
                        save(path,trial)
                    v=read(path)
                    trials[arm]=v
                    if 'ineligible' in v:
                        assert arm=='stale'
                        continue
                    assert (v['episode_id'],v['scene'],v['label'])==(eid,r['scene'],arm)
                    o=trials['original']
                    assert v['xyz'][:r['h']+1]==o['xyz'][:r['h']+1]
                    assert v['point']==o['point']
                row=dict(eid=eid,seed=100,gpu=args.gpu,pid=os.getpid(),utc=utc(),alias=alias,
                         success={a:v.get('success') for a,v in trials.items()})
                save(folder/'scored.json',row)
                print('SCORED',json.dumps(row),flush=True)


if __name__=='__main__':main()
