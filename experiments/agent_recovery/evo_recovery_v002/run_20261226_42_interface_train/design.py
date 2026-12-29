"""Control labels are set outside the learner. Only executed correction motions define the two contexts."""
from pathlib import Path
from collections import Counter
import hashlib
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
BASE=HERE.parent
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
REFERENCE=BASE/'run_20261226_03_oracle'
DIRECTION=BASE/'run_20261226_13_heading'
CHOICE=BASE/'run_20261226_25_yaw_choice'
SOURCE=BASE/'run_20261226_35_scenes'
STRUCTURE=BASE/'run_20261226_34_train'
sys.path[:0]=[str(ROOT),str(BASE),str(DIRECTION),str(CHOICE),str(REFERENCE)]
from run import extra,trial,YAW,ARMS
from prepare_heading import side
from learn import assignments,keys
from paired import read,table,dump
from core.evo_turnback.choice import sector,empty,update,prefer,pooled,COLD,WARM
from core.evo_continuation.episode import hash_json
from scripts.evo_episodes import once
from scripts.evo_workers import save,digest,utc,freeze,claim,enter
from scripts.evo_train_env import training_worlds

BLOCKS=4
N=384
SOURCE_DIGEST='a685f95b8f6d4e56ec8fefe4169a09e5d2e30a2a17fdbd978054628b61ce02b9'


def names():
    points=[STRUCTURE/'partition.csv',BASE/'paired.py',DIRECTION/'run.py',DIRECTION/'prepare_heading.py',
            CHOICE/'learn.py',ROOT/'core/evo_turnback/choice.py',BASE/'run_20261226_05_transfer/partition.py',
            REFERENCE/'prepare.py',ROOT/'scripts/evo_episodes.py',ROOT/'scripts/evo_train_env.py',
            ROOT/'scripts/evo_replay.py',ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py']
    points+=[HERE/p for p in ('design.py','prepare_interface.py','start.sh','learn_interface.py')]
    for f in ['evo_handoff','evo_continuation']:points+=list((ROOT/'core'/f).glob('*.py'))
    return points


def order(r):
    x=f"evonav-interface-state-v1/{r['scene']}/{r['eid']}"
    return hashlib.sha256(x.encode()).hexdigest()


def choose_rows(rows,k,bank):
    organized=[]
    for i,r in enumerate(sorted(rows,key=order)):
        state=YAW[i%2]
        cell,angle=keys(r,state)
        organized.append(dict(eid=r['eid'],state=state,sector=cell,angle=angle,i=i))
    return list(assignments(organized,k,bank))


def publish(stage,rows,policy):
    labels=choose_rows(rows,stage,policy)
    v=dict(stage=stage,policy=policy,labels=labels)
    p=OUT/f'choices-{stage}.json'
    once(p,v)
    stamp=OUT/f'published-{stage}.json'
    if not stamp.exists():save(stamp,dict(utc=utc(),payload=digest(p)))
    assert read(stamp)['payload']==digest(p)
    return labels


def controller(bank):
    return dict(choices={key:prefer(v) for key,v in bank.items()},pooled=prefer(pooled(bank)))


def task(k,e):
    return OUT/f'block{k}'/('episode-'+e)


def checkpoint(k):return OUT/f'G{k}.json'


def observations(k,assigned):
    records=[]
    for a in assigned:
        d=task(k,a['eid'])
        assert (d/'scored.json').exists()
        ctx,action,success=read(d/'feedback.json')
        assert ctx==a['sector'] and action==a['arm'] and success in (0,1)
        records.append((ctx,action,success))
    return records


class Clock:
    """Include all physical steering and navigation after the first external action."""
    def __init__(self,world,t,h):
        self.world=world
        self.t=t
        self.position=0
        self.taken=[]
        self.h=h
        self.images=hashlib.sha256()

    def reset(self):
        self.world.reset()
        self.images.update(bytes([255]))
        self.images.update(self.world.image().tobytes())

    def __getattr__(self,key):return getattr(self.world,key)

    def step(self,a):
        if self.position==self.t:self.begin=time.perf_counter()
        self.world.step(a)
        self.taken.append(a)
        self.position+=1
        if self.position<=self.h+6:
            self.images.update(bytes([a]))
            self.images.update(self.world.image().tobytes())
            if self.position==self.h:self.before_turns=self.images.hexdigest()

    def score(self):
        q=self.world.score()
        self.seconds=time.perf_counter()-self.begin
        return q


def roll(world,expert,r,st,arm):
    proxy=Clock(world,r['t'],r['h'])
    result=trial(proxy,expert,r,st,arm)
    h=r['h']+6
    q=keys(r,st)
    assert proxy.taken==r['actions']+extra(r,st)+result['actions']
    executed=''.join('SFLR'[m] for m in proxy.taken[r['t']:h])
    assert q==sector(executed)
    assert result['episode_id']==r['eid'] and result['scene']==r['scene']
    assert proxy.position==h+len(result['actions'])<=500 and 0<proxy.seconds<=result['elapsed']
    assert len(result['xyz'])==proxy.position+1
    result.update(t=r['t'],handback=h,moves=h-r['t'],since_takeover=proxy.seconds,
                  before_turns=proxy.before_turns,through_turns=proxy.images.hexdigest(),
                  correction=executed,sector=q[0],angle=q[1],seed=100)
    return result
