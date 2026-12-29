"""Native expert acts while a single ordered stream of M192 reviews runs in parallel."""
import json
import os
from pathlib import Path
import socket
import shutil
import tempfile
import time

from common import MODEL, CLOCKS, DATASETS, EXPERTS, fixed10, tasks, settled, utc, write
from core.evo_recovery import ACTIONS
from core.evo_recovery.experts import Experts
from core.evo_recovery.habitat import World
from core.evo_recovery.m192_async import AsyncEpisode

class Reader:
    def __init__(self,path):
        self.path=path
    def __call__(self,t,job,frames,data,system,**fmt):
        start=time.perf_counter()
        assert frames and all(t.image(i).is_file() for i in frames)
        q=dict(folder=str(t.image(frames[-1]).parent), frames=frames, end=t.frame,
               kind='stage' if job=='stop' else job, data=data, system=system, schema=fmt.get('schema'))
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(300)
            sock.connect(self.path)
            sock.sendall((json.dumps(q)+'\n').encode())
            with sock.makefile('rb') as response:
                out=json.loads(response.readline(2**21))
        end=time.perf_counter()
        t.event('inference',job=job,frame=t.frame,elapsed=end-start,
                begin_s=start-t.start,end_s=end-t.start,
                data=data,frames=frames,**out)
        return dict(frames=frames,data=data,answer=out['answer'])

class LiveEpisode(AsyncEpisode):
    """Use fixed10 by default. The timing benchmark explicitly disables recovery."""
    def __init__(self,*args,checkpoints=fixed10,**kwargs):
        super().__init__(*args,checkpoints=checkpoints,**kwargs)
        self.version=MODEL+'-M192-live-v2-'+('recovery' if self.cfg.max_interventions else 'passive')
        self.policy_intervals=[]
        self.started_unix_s=time.time()-(time.perf_counter()-self.trace.start)

    def _monitor(self,restored=None):
        self.reset_s=time.perf_counter()-self.trace.start
        super()._monitor(restored)
    def _predict(self,session,label):
        # Time just the policy proposal, without waiting at the next review boundary.
        begin=time.perf_counter()
        plan=super()._predict(session,label)
        self.policy_intervals.append((begin-self.trace.start,time.perf_counter()-self.trace.start))
        return plan

    def _commit(self,actor,action,proposal_id):
        super()._commit(actor,action,proposal_id)
        if action=='stop' or not self.trace.left or self.world.done:
            self.expert_s=time.perf_counter()-self.trace.start
        # A budget cut has no next proposal. Process a due last motion window
        # only, without injecting an extra action or a synthetic STOP review.
        if action!='stop' and (not self.trace.left or self.world.done):
            self.monitor.check({'actions':[None]})

def summarize(trial,row,c,arm):
    assert row['takeovers']==row['external_moves']==row['probes']==0 and not row['decisions']
    assert row['episode_id']==c['episode'] and row['scene']==c['scene'] and row['seed']==100
    assert row['instruction'].strip()==c['instruction']
    actions=[ACTIONS.index(r['executed']) for r in trial.trace.rows[1:]]
    assert 0<len(actions)==row['steps']<=500 and 0 not in actions[:-1]
    events=[json.loads(line) for line in (trial.trace.root/'events.jsonl').read_text().splitlines()]
    def log(kind): return [r for r in events if r['kind']==kind]
    reviews=log('review')
    assert [(r['start'],r['end'],r['stop']) for r in reviews]==list(CLOCKS[arm](actions))
    assert len(reviews)==len(log('review_start'))
    if actions[-1]==0:
        assert reviews[-1]['decided_at']==row['steps']-1
        assert reviews[-1]['seconds']<=log('observation')[-1]['seconds']
    assert len(log('inference'))==row['model_calls']
    waits={kind:sum(r['wait_s'] for r in reviews if r['barrier']==kind)
           for kind in ['next_window','next_stop','terminal']}
    # Any review scheduled after the last budgeted motion cannot block the expert.
    on_path=[r for r in reviews if r['barrier'] in ('next_window','next_stop')
             and r['decided_at']<row['steps']]
    expert_wait=sum(r['wait_s'] for r in on_path)
    # Convert each proposal event's elapsed time to a policy interval. The
    # enclosing monotonic interval excludes all later window waits.
    assert len(trial.policy_intervals)==len(log('proposal'))
    policy=[(max(start,e['seconds']-e['elapsed']),min(end,e['seconds']))
            for (start,end),e in zip(trial.policy_intervals,log('proposal'))]
    inference=[(e['begin_s'],e['end_s']) for e in log('inference')]
    overlap=sum(max(0.,min(b,d)-max(a,c)) for a,b in policy for c,d in inference)
    # Count continued navigation before a review completed, including simulator steps.
    completed_during=sum(any(c<b<d for c,d in inference) for a,b in policy)
    motion_times=[e['seconds'] for e in log('observation') if e['executed'] not in (None,'stop')]
    moves_during=sum(any(c<t<d for c,d in inference) for t in motion_times)
    inflight=sum(any(start['seconds']<t<review['finished_s'] for t in motion_times)
                 for start,review in zip(log('review_start'),reviews) if not review['stop'])
    total=row['seconds']
    assert 0<=expert_wait<=trial.expert_s<=total
    assert 0<=sum(waits.values())<=total
    return dict(tag=c['tag'],group=c['group'],expert=c['expert'],episode=c['episode'],
        arm=arm,model=MODEL,seed=row['seed'],success=row['success'],spl=row['spl'],takeovers=0,
        steps=row['steps'],actions=''.join('SFLR'[a] for a in actions),
        native_calls=row['native_calls'],checks=len(reviews),calls=row['model_calls'],
        alarm=int(any(r['alarm'] for r in reviews)),early=int(any(r['alarm'] and not r['stop'] for r in reviews)),
        reset_s=trial.reset_s,after_reset_s=trial.expert_s-trial.reset_s,
        expert_s=trial.expert_s,expert_wait_s=expert_wait,expert_waits=len(on_path),
        policy_overlap_s=overlap,proposals_during_review=completed_during,
        moves_during_review=moves_during,reviews_with_progress=inflight,started_unix_s=trial.started_unix_s,
        finished_unix_s=trial.started_unix_s+total,
        expert_active_s=trial.expert_s-expert_wait,after_expert_s=total-trial.expert_s,
        wall_s=total,execution_s=total-sum(waits.values()),window_s=waits['next_window'],
        before_stop_s=waits['next_stop'],terminal_s=waits['terminal'],
        without_stop_wait_s=total-waits['next_stop']-waits['terminal'],
        wait_s=sum(waits.values()),policy_s=sum(e['elapsed'] for e in log('proposal')),
        supervisor_s=sum(e['elapsed'] for e in log('inference')),
        engine_s=sum(e['engine_s'] for e in log('inference')),
        tokens=sum(e['tokens'] for e in log('inference')),finished=utc())

def run(expert,session,sock,config,dataset,*,max_interventions,max_moves):
    import habitat
    import torch
    # Recovery changes the trajectory. Never reuse or publish a passive timing result for it.
    clocks={'fixed10':fixed10} if max_interventions else CLOCKS
    def destination(arm,c):
        if max_interventions:
            return session/'recovery'/arm/c['tag']/'final.json'
        return settled(arm,c)

    started=time.monotonic()
    reader=Reader(sock)
    factory=Experts(EXPERTS[expert],100)
    print(utc(),'loaded',expert,time.monotonic()-started,flush=True)
    for g in DATASETS:
        rows=[c for c in tasks() if c['expert']==expert and c['group']==g]
        order={c['tag']:i for i,c in enumerate(rows)}
        rows=[c for c in rows if any(not destination(a,c).exists() for a in clocks)]
        if not rows:continue
        cfg=config(expert,g,rows,max_interventions=max_interventions,max_moves=max_moves)
        settings,ds=dataset(cfg,rows)
        with habitat.Env(config=settings,dataset=ds) as env:
            for c,ep in zip(rows,ds.episodes):
                arms=list(clocks)
                if (order[c['tag']]+int(expert=='asena'))%2: arms.reverse()
                for arm in arms:
                    target=destination(arm,c)
                    if target.exists():continue
                    archive=target.parent/session.name
                    target.parent.mkdir(parents=True,exist_ok=True)
                    # Keep the wall clock independent of stalls on the shared NFS mount.
                    with tempfile.TemporaryDirectory(prefix='trace-',dir=str(Path(sock).parent)) as d:
                        work=Path(d)
                        write(session/'active.json',dict(utc=utc(),tag=c['tag'],arm=arm,
                              folder=str(work),archive=str(archive)))
                        world=World(env,ep,100)
                        try:
                            trial=LiveEpisode(work,world,factory,reader,None,cfg,checkpoints=clocks[arm])
                            result=trial.run()
                            if max_interventions:
                                record=dict(result,tag=c['tag'],arm=arm,model=MODEL,wall_s=result['seconds'],
                                            max_interventions=max_interventions,max_moves=max_moves)
                            else:
                                record=summarize(trial,result,c,arm)
                        finally:
                            copy_start=time.perf_counter()
                            shutil.copytree(work,archive,copy_function=shutil.copyfile)
                        record['archive_s']=time.perf_counter()-copy_start
                    record.update(session=session.name,gpu=os.environ['CUDA_VISIBLE_DEVICES'])
                    write(target,record)
                    print(utc(),arm,c['tag'],record['steps'],record['wall_s'],flush=True)
                    del trial,world
                    if expert=='streamvln':torch.cuda.empty_cache()
