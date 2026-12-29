"""Live first. Any other inputs use fresh physical replays only after the declared score."""
from argparse import ArgumentParser
from contextlib import ExitStack
from dataclasses import replace
import os
from pathlib import Path
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
PREVIOUS=BASE/'run_20261226_36_frozen'
LEARN=BASE/'run_20261226_42_interface_train'
YAW=BASE/'run_20261226_21_relapse'
sys.path[:0]=[str(ROOT),str(BASE),str(PREVIOUS),str(YAW)]
import fixed
from fixed import read,digest,rows,SPLITS,MANIFEST
from scripts.evo_episodes import record_events,once
from scripts.evo_workers import enter,freeze,claim,resident,save,utc
from scripts.evo_train_env import segment_only,drop_metrics
from core.evo_handback import load_state,DEFAULT,decide
from core.evo_handoff.stream import sample_before
from core.evo_resume.judge import FrozenJudge
from core.evo_continuation.episode import hash_json
from core.evo_recovery_nav import EvoRecoveryNav
from core.evo_turnback.choice import prefer,pooled,COLD,WARM
from core.evo_turnback.arc import stop_turn

ARMS=(COLD,WARM,'repeat')
REFS=('native',*ARMS,'manual')


def episode(stage,e):
    return OUT/stage/'episodes'/('episode-'+e)


def source():
    files,upstream=fixed.train.base.resources()
    files+=[HERE/f for f in ('deploy.py','start.sh','score_online.py','test_online.py')]
    files+=[PREVIOUS/f for f in ('fixed.py','score_frozen.py','partition.csv')]
    files+=[ROOT/'core'/f for f in ('evo_handback.py','evo_recovery_nav.py','evo_turnback/choice.py')]
    files+=[ROOT/'scripts'/f for f in ('evo_train_env.py','evo_workers.py','evo_episodes.py')]
    files+=list((ROOT/'core/evo_recovery').glob('*.py'))
    files+=[fixed.train.SPEC,ROOT/'core/rxr_handoff.py',ROOT/'core/paths.py',
            ROOT/'backbone/streamvln/streamvln/streamvln_eval_rxr.py',
            ROOT/'tests/test_evo_resume.py',ROOT/'tests/test_evo_continuation.py']
    files+=[BASE/'paired.py',BASE/'geometry.py',YAW/'relapse.py',BASE/'run_20261226_03_oracle/prepare.py',
            fixed.LONG/'split.py',fixed.BASE/'partition.py',fixed.TRAIN/'report_train.py',
            fixed.TRAIN/'learn_scenes.py',LEARN/'design.py',ROOT/'backbone/streamvln/config/vln_r2r.yaml',
            ROOT/'backbone/streamvln/config/vln_rxr.yaml',ROOT/'backbone/streamvln/streamvln/rxr_dataset.py']
    return sorted(set(files)),upstream


def design():
    files,upstream=source()
    return dict(snapshot={str(p.relative_to(ROOT)):digest(p) for p in files},upstream=upstream,
        manifest=MANIFEST,training=LEARN.name,physical=90,tau=2.54,window=3,seed=100,budget=500,
        refs=list(REFS),population='r2r',primary='SR',alternatives=['open','rxr'])


def decisions(bank):
    return {cell:prefer(v) for cell,v in bank.items()}


def approved():
    bank=load_state()
    assert digest(DEFAULT)==digest(OUT.parent/LEARN.name/'G4.json')
    meta=read(DEFAULT.with_suffix('.source.json'))
    assert meta['source']==LEARN.name and len(meta['chain'])==4
    group={v['scene'] for v in fixed.train.rows()}
    assert not group & {v['scene'] for v in rows()}
    return bank,dict(design=digest(HERE/'design.json'),policy=digest(DEFAULT),
           choices=decisions(bank),pooled=prefer(pooled(bank)),manual=dict(straight=WARM,turned=COLD))


def publish(stage):
    if stage=='design':
        assert not (PREVIOUS/'summary.json').exists() and not (LEARN/'summary.json').exists()
        assert len(rows())==300
        once(HERE/'design.json',design())
        print('design',digest(HERE/'design.json'))
    else:
        assert design()==read(HERE/'design.json')
        _,d=approved()
        once(HERE/'decision.json',d)
        if not (HERE/'published.json').exists():
            save(HERE/'published.json',dict(utc=utc(),seal=digest(HERE/'decision.json')))
        assert read(HERE/'published.json')['seal']==digest(HERE/'decision.json')
        print(d['choices'],d['pooled'],'seal',digest(HERE/'decision.json'))


class Controls(EvoRecoveryNav):
    """The policy's first call is untouched. The replay wrapper can force only the input."""
    fixed=None

    def _input(self,d,rgb):
        if self.fixed is None:return super()._input(d,rgb)
        arm=COLD if self.fixed==COLD else WARM
        slots=() if arm==COLD else tuple(sample_before(d.frame))
        forced=replace(d,arm=arm,slots=slots)
        if self.fixed=='repeat':
            image=self.world.image()
            return forced, 'repeat', lambda i: (d.frame,image)
        return super()._input(forced,rgb)

    def replay_controls(self,s,bank):
        if not s['plan']:return {}
        assert s['live']['selected'] in (COLD,WARM)
        controls={}
        for arm in ARMS:
            if arm==s['live']['selected']:continue
            start=time.perf_counter()
            self._restore()
            self.fixed=arm
            try:
                with self.expert.isolate():
                    v=self._continue(bank,s['plan'])
            finally:self.fixed=None
            v['including_restore']=time.perf_counter()-start
            controls[arm]=v
        return controls


def resolve(s,arm):
    if not s['plan'] or arm==s['live']['selected']:return s['live']
    return s['controls'][arm]


def identity(s):
    """Require identical live behavior when a technical retry interrupts diagnostics."""
    keys=('eid','block','seed','policy','prefix','prefix_actions','t','b','plan','alarm')
    return dict({k:s[k] for k in keys},pending=s.get('pending'),
                live={k:v for k,v in s['live'].items() if k!='elapsed'})


def check(s,bank):
    q=s['live']
    t=s['t']
    assert s['seed']==100 and s['policy']==hash_json(bank)
    assert t==len(s['prefix_actions']) and t<=500
    assert s['alarm']==(q['handback'] is not None)
    assert q['actions'].startswith(s['prefix_actions']+s['plan'])
    assert (s['b'] is None)==(not s['plan'])
    assert not s['plan'] or stop_turn(s['rewind'],90)==s['plan']
    assert len(s['controls'])==(2 if s['plan'] else 0)
    assert len(q['actions'])==q['steps']<=500 and q['episode_id']==s['eid']
    if not s['alarm']:
        assert t==q['steps'] and q['selected']=='native'
        return
    assert s['checks'][-1]['t']==t and s['checks'][-1]['alarm']
    assert t+len(s['plan'])==q['handback']<q['steps']
    if not s['plan']:
        assert q['selected']==COLD and not q['slots'] and q['start_hash']==s['prefix']
        return
    h=q['handback']
    d=decide(bank,frame=h,correction=q['actions'][t:h])
    assert (d.sector,d.angle,d.arm)==(q['sector'],q['angle'],q['selected'])
    for arm in ARMS:
        v=resolve(s,arm)
        assert all(q[k]==v[k] for k in ('episode_id','scene','handback','moves','start_hash','rgb','depth','sector','angle','selected'))
        assert v['actions'][:h]==q['actions'][:h] and h<len(v['actions'])==v['steps']<=500
        assert v['slots']==(sample_before(h) if arm!=COLD else [])
        assert v['executed_input']==arm
        assert v['source_frames']==([h]*8 if arm=='repeat' else v['slots'])
        assert len(v['source_hashes'])==len(v['source_frames'])
        if arm=='repeat':assert v['source_hashes']==[v['rgb']]*8
        assert v['calls']>=1 and v['moves']==h-t<=52


def run_one(world,expert,judge,bank,stage,e,dest,args):
    started=utc()
    begin=time.perf_counter()
    def commit(v):once(dest/'commit.json',v)
    with tempfile.TemporaryDirectory(prefix='evonav-live-',dir='/tmp') as folder:
        path=Path(folder)
        try:
            controller=Controls(path,world(e),expert,judge)
            s=controller.run(bank,commit=commit)
            s.update(eid=e,block=stage,policy=hash_json(bank),seal=args.seal,
                     elapsed=time.perf_counter()-begin)
            assert (dest/'commit.json').exists()==s['alarm']
            # Persist the live endpoint before running even the first control.
            stamp=dest/f'live-{args.gpu}-{os.getpid()}-{time.time_ns()}.json'
            save(stamp,s)
            once(dest/'live_identity.json',identity(s))
            controls=controller.replay_controls(s,bank)
        finally:
            archive=record_events(path,dest)
    s.update(controls=controls,stamp=stamp.name,stamp_digest=digest(stamp),archive=archive,
             gpu=args.gpu,pid=os.getpid(),started=started,ended=utc(),total=time.perf_counter()-begin)
    check(s,bank)
    save(dest/'scored.json',s)


def main():
    p=ArgumentParser()
    p.add_argument('--gpu',type=int,required=True)
    p.add_argument('--stage',required=True,choices=SPLITS)
    p.add_argument('--seal',required=True)
    p.add_argument('--worker',action='store_true')
    p.set_defaults(expert='streamvln')
    args=p.parse_args()
    enter(HERE/'deploy.py',args)
    assert digest(HERE/'decision.json')==args.seal==read(HERE/'published.json')['seal']
    assert design()==read(HERE/'design.json')
    bank,decision=approved()
    assert decision==read(HERE/'decision.json')
    stage=args.stage
    output=OUT/stage
    metadata=rows(stage)
    ids=[v['eid'] for v in metadata]
    benchmark='opennav100' if stage=='open' else stage
    files,upstream=source()
    files+=[DEFAULT,DEFAULT.with_suffix('.source.json'),HERE/'decision.json',HERE/'design.json']
    assert upstream==read(fixed.train.OUT/'launch.json')['protocol']['source']
    frozen=read(HERE/'design.json')['snapshot']
    for src in (fixed.train.OUT,OUT.parent/LEARN.name):
        old=read(src/'launch.json')['snapshot']
        assert all(old[k]==frozen[k] for k in frozen.keys() & old.keys())
    freeze(output,files,dict(benchmark=benchmark,stage=stage,episodes=ids,seed=100,expert=args.expert,
        seal=args.seal,policy=hash_json(bank),manifest=MANIFEST,budget=500,physical=90,window=3,tau=2.54))
    with ExitStack() as stack:
        with segment_only():world,expert,progress=stack.enter_context(resident(args,ids,output,benchmark=benchmark))
        drop_metrics(expert)
        progress('loading_judge')
        judge=stack.enter_context(FrozenJudge(output/f'judge-{args.gpu}-{os.getpid()}-{time.time_ns()}.log'))
        import torch
        for r in metadata:
            e=r['eid']
            dest=episode(stage,e)
            with claim(dest) as ok:
                if not ok:continue
                if len(list(dest.glob('failure-*.json')))>=2:raise RuntimeError('Inspect failures')
                progress('running',block=stage,eid=e,judge=judge.info)
                begin=time.perf_counter()
                try:run_one(world,expert,judge,bank,stage,e,dest,args)
                except Exception as ex:
                    save(dest/f'failure-{os.getpid()}-{time.time_ns()}.json',dict(utc=utc(),error=repr(ex)[:800],
                                                                           elapsed=time.perf_counter()-begin))
                    raise
                print('SCORED',e,flush=True)
                torch.cuda.empty_cache()


if __name__=='__main__':
    if sys.argv[1:] in (['design'],['seal']):publish(sys.argv[1])
    else:main()
