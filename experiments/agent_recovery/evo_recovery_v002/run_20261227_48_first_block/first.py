"""Teacher-force exactly one complete generated block. No change to a model or later call."""
from copy import copy
import hashlib
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
DESIGN=HERE.parent/'run_20261226_42_interface_train'
LINK={'initial':'run_20261226_13_heading','followup':'run_20261226_43_interface_eval'}
IDS={'initial':'f3c489bd08d9987656ac0c9f5d51985d30579ecf019e9202dea0de937fc13a34',
     'followup':'68f60849694989ea411669bf5f31639d81e4c19f5422099de5726bd5a3fe58d1'}
sys.path.insert(0,str(DESIGN))
from design import digest, read, roll, hash_json, names, YAW
from scripts.evo_replay import ACTIONS
from core.evo_handoff.stream import sample_before

HEADER=[151644,77091,198]
ARMS={'C':'original','H':'history','R':'repeat'}
CELLS=('CC','HH','RR','HC','CH','HR','RH')


def tasks(stage,*,execute=False):
    d=OUT.parent/LINK[stage]
    if execute:
        assert (HERE.parent/LINK[stage]/'summary.json').is_file(), 'Require completed primary study'
    p=d/('heading.json' if stage=='initial' else 'positions.json')
    assert digest(p)==IDS[stage]
    rows=read(p)
    assert len(rows)==len({r['eid'] for r in rows})==dict(initial=82,followup=63)[stage]
    assert all(r['h']==len(r['actions']) and r['h']+6<500 and r['goal_dist']>=3 for r in rows)
    return rows


def files():
    ps=names()+[HERE/n for n in ('first.py','cross.py','analyse.py','test_first.py','start.sh')]
    ps += list((ROOT/'core/evo_recovery').glob('*.py'))
    ps += [ROOT/x for x in ('core/paths.py','core/rxr_handoff.py','scripts/evo_workers.py',
                  'backbone/streamvln/streamvln/streamvln_eval_rxr.py',
                  'backbone/streamvln/config/vln_r2r.yaml','scripts/evaluate.py')]
    ps.append(HERE.parent/'run_20261226_04_crossed/report.py')
    return sorted(set(ps))


def signature():
    return hash_json(dict(inputs=IDS,files={str(n.relative_to(ROOT)):digest(n) for n in files()}))


class TokenConstraint:
    """Copy rather than overwrite scores, preserving the raw logit readout."""

    def __init__(self,tokens):
        self.target=list(tokens)
        self.used=0

    def __call__(self,input_ids,scores):
        import torch
        assert scores.ndim==2 and scores.shape[0]==1 and self.used<len(self.target)
        index=self.target[self.used]
        self.used+=1
        assert 0<=index<scores.shape[-1]
        x=torch.full_like(scores,-torch.inf)
        x[:,index]=0.
        return x


class FirstBlock:
    def __init__(self,model,target=None):
        self._wrapped=model
        self.target=target
        self.record=None
        self.calls=0

    def __getattr__(self,name):
        return getattr(self._wrapped,name)

    def generate(self,**kw):
        self.calls+=1
        if self.calls>1:
            return self._wrapped.generate(**kw)
        import torch
        assert not kw['do_sample'] and kw['num_beams']==1 and kw['past_key_values'] is None
        assert 'logits_processor' not in kw
        kwargs=dict(kw,output_logits=True)
        if self.target is not None:
            force=TokenConstraint(self.target)
            kwargs.update(logits_processor=[force])
        result=self._wrapped.generate(**kwargs)
        tokens=result.sequences[0].tolist()
        if self.target is not None:
            assert tokens==self.target and force.used==len(tokens)
        assert tokens[:len(HEADER)]==HEADER and len(tokens)==len(result.logits)
        logits=torch.cat([v.float() for v in result.logits])
        logp=torch.log_softmax(logits,dim=-1)
        idx=result.sequences[0].unsqueeze(-1)
        greedy=logp.argmax(dim=1).tolist()
        nll=(-logp.gather(1,idx)).flatten().tolist()
        assert all(0<=v<1.e6 for v in nll)
        self.record=dict(tokens=tokens,nll=nll,greedy=greedy,forced=self.target is not None,
                         prompt=hash_json(kw['inputs'][0].tolist()),images=kw['images'].shape[1])
        return result


class FirstSensors:
    """Hash observations after each executed command up to the next generation."""
    def __init__(self,world,model):
        self.world=world
        self.model=model
        self.sensors=[]

    def __getattr__(self,name):
        return getattr(self.world,name)

    def step(self,action):
        self.world.step(action)
        if self.model.calls==1:
            frame=hashlib.sha256()
            frame.update(bytes([action]))
            frame.update(self.world.image().tobytes())
            frame.update(self.world.obs['depth'].tobytes())
            self.sensors.append(frame.hexdigest())


def launch(world,expert,r,view,memory,donor):
    """The host copy reuses the same single frozen network and allocates a clean session."""
    wrapper=FirstBlock(expert.policy.model,donor)
    host=copy(expert)
    host.policy=copy(expert.policy)
    host.policy.model=wrapper
    assert host.slots is expert.slots
    watched=FirstSensors(world,wrapper)
    q=roll(watched,host,r,view,ARMS[memory])
    q.update(first=wrapper.record,model_calls=wrapper.calls,sensors=watched.sensors)
    assert q['first']['images']==(1 if memory=='C' else 9)
    assert q['slots']==sample_before(r['h']) and len(host.slots)==3
    return q


def reference(cell,token_map):
    # When a recipient itself naturally generated the entire donor token string,
    # its original continuation is the exact intervention and needs no replay.
    m,b=cell
    if m==b:
        return cell
    for previous in CELLS[:CELLS.index(cell)]:
        if previous[0]==m and token_map[previous[1]]==token_map[b]:
            return previous
    return cell


def check(q,recipient,donor):
    """Audit the recipient input, donor output, path and consumed part of the queue."""
    assert q['first']['tokens']==donor['first']['tokens']
    assert q['initial']==donor['initial']
    assert q['first']['prompt']==recipient['first']['prompt'] and q['arm']==recipient['arm']
    assert q['state']==donor['state']==recipient['state']
    assert q['point']==recipient['point']==donor['point']
    assert q['through_turns']==donor['through_turns']==recipient['through_turns']
    assert q['handback']==recipient['handback']==donor['handback']
    h=q['handback']
    n=min(len(q['initial']),len(q['actions']))
    assert n==min(len(donor['initial']),len(donor['actions']))
    assert n>0 and q['actions'][:n]==donor['actions'][:n]==[ACTIONS.index(a) for a in q['initial'][:n]]
    assert q['xyz'][:h+n+1]==donor['xyz'][:h+n+1]
    assert len(q['sensors'])==n and q['sensors']==donor['sensors']
    assert len(q['xyz'])==h+len(q['actions'])+1<=501
    assert 0 not in q['actions'][:-1] and q['success'] in (0,1)
    if len(q['actions'])>len(q['initial']):
        assert q['model_calls']>1
    assert len(q['first']['nll'])==len(q['first']['tokens'])


def first_difference(q,recipient):
    left=q['first']['tokens']
    right=recipient['first']['tokens']
    k=next((j for j,(a,b) in enumerate(zip(left,right)) if a!=b),None)
    if k is None:
        assert left==right
        return None
    assert k>=len(HEADER)
    return k


if __name__=='__main__':
    print(signature())
