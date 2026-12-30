"""Short hardware integration probe. No decisions from this probe enter evaluation scores."""
import json, os, tempfile, time
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import torch
from core.evo_recovery import ACTIONS
from core.evo_recovery.memory import Trace
from core.evo_recovery.habitat import World
from scripts.v3b_pool import broker
from scripts.v3b_pool.sessions import Resident
from scripts.v3b_api_pool import ApiBroker
from backbone.dualvln.habitat import cohort,Navigation
from backbone.dualvln.policy import DualVLN

def run(out):
    import habitat
    torch.cuda.set_per_process_memory_fraction(0.43)
    seed=100
    cfg=SimpleNamespace(benchmark='opennav100',ids=['11'],seed=seed,budget=500)
    conf,ds=cohort(cfg)
    started=time.monotonic()
    policy=DualVLN(seed=seed)
    print('Loaded',policy.attention,'MiB',torch.cuda.memory_allocated()//2**20,flush=True)
    resident=Resident(policy,None)
    pool=ApiBroker(out,secret=None,cap=2)
    tag='5-3-probe'
    lane,other=pool.join(tag,'dualvln')
    with tempfile.TemporaryDirectory(dir='/tmp') as tmp, habitat.Env(config=conf,dataset=ds) as env:
        world=World(env,ds.episodes[0],seed)
        world.reset()
        obs=world.obs
        assert obs['rgb_down'].shape==obs['rgb'].shape==(480,640,3) and not np.array_equal(obs['rgb'],obs['rgb_down'])
        d=Path(tmp);(d/'key').write_bytes(os.urandom(32))
        t=Trace(out,500,thumbnails=False)
        t.observe(world.image())
        calls=[]
        def step(session):
            plan=session.propose(world.obs,t.frame)
            calls.extend(plan['dual_calls'])
            t.event('proposal',frame=t.frame,plan=plan)
            action=plan['actions'][0]
            print('frame',t.frame,action,plan['dual_calls'],flush=True)
            world.step(ACTIONS.index(action))
            t.observe(world.image(),'expert',ACTIONS.index(action))
            return action
        with broker.publish(d,tag,resident):
            nav=Navigation('dualvln',pool,lane,d,'11')
            nav.env=env;nav.reserve(False)
            sess=nav.open(world.instruction,[],t)
            for i in range(12):
                if step(sess)=='stop':raise RuntimeError('Need a nonterminal handback example')
                if i>=4 and any(c['system']==1 for c in calls):break
            sess.close(recovery=True)
            assert not pool.leases and not resident.session
            # Another episode may borrow the entire frozen expert during Recovery.
            nav2=Navigation('dualvln',pool,other,d,'probe-b')
            nav2.env=env;nav2.reserve(False)
            s2=nav2.open('Turn right.',[],t)
            assert resident.session.instruction=='Turn right.' and not resident.session.history
            s2.close()
            world.step(2);t.observe(world.image(),'external',2)
            cmd='Turn right. '+world.instruction
            new=nav.open(cmd,[],t)
            assert resident.session.instruction==cmd and not resident.session.history and not resident.session.pending
            step(new);new.close()
            assert not pool.leases and not resident.session
            assert env._elapsed_steps==t.frame
        totals={str(k):sum(c['system']==k for c in calls)for k in (1,2)}
        assert min(totals.values())>0
        result=dict(check='hardware_smoke',episode='11',seed=seed,attention=policy.attention,
             parameters=sum(p.numel() for p in policy.model.parameters()),views=list(obs['rgb'].shape),
             actions=t.frame,calls=totals,external=1,fresh_handback=True,lease_reused=True,
             elapsed_s=round(time.monotonic()-started,2),peak_mib=torch.cuda.max_memory_allocated()//2**20)
        (out/'smoke.json').write_text(json.dumps(result,indent=2)+'\n')
        print(result,flush=True)

if __name__=='__main__':
    import sys
    run(Path(sys.argv[1]))
