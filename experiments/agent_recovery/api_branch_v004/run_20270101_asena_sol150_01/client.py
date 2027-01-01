"""An isolated Habitat world. Only the immutable per-episode lease uses the live model."""
import json
import os
from pathlib import Path
import sys
import time
import traceback
from design import OUT, SOURCE, ROOT, HERE, config, read, check, protocol, save, utc
import arms
import branches
import isolation
import service
import transport
from core.evo_recovery.habitat import World, cohort
from scripts import v3b_api_pool
from scripts.evo_workers import claim
from scripts.v3b_pool import sessions, broker


def stopped():
    return any((OUT/name).exists() for name in ('stop','halt.json','pause'))


def score(env, ep, cfg, arm, eid, tag, lane, q, pool, directory, local, prompts):
    out = OUT/arm
    work = out/'workers'/tag/lane
    work.mkdir(parents=True, exist_ok=True)
    folder = out/'episodes'/eid
    with claim(folder) as acquired:
        if not acquired or not isolation.can_attempt(out, folder):
            return
        nav = sessions.Navigation(cfg.expert, pool, lane, directory, eid, seed=cfg.seed)
        agent = episode = None
        try:
            nav.reserve(False)
            if stopped():
                return
            attempt = folder/f'attempt-{time.time_ns()}'
            attempt.mkdir()
            start = time.time()
            save(attempt/'start.json',dict(start=start,utc=utc(),worker=tag,lane=lane,arm=arm,
                 gpu=int(nav.tag.split('-')[0]),qwen_gpu=q,resident=nav.tag,pid=os.getpid()))
            try:
                world = World(env, ep, cfg.seed)
                if arm=='C':
                    row = branches.run(attempt,world,nav,local,work,prompts,pool,lane,cfg,SOURCE)
                else:
                    Episode, Agent = arms.install(arm)
                    agent = Agent(work,prompts,pool,lane)
                    episode = Episode(attempt,world,nav,local,agent,cfg)
                    episode.version = 'api_v3b_v004_asena_sol_'+arm
                    row = episode.run()
                check((row['episode_id'],row['seed'],row['expert'],row['budget'])==
                      (eid,100,'asenavln',500),'wrong result identity')
                check(read(attempt/'result.json')==json.loads(json.dumps(row,allow_nan=False)),
                      'incomplete commit')
                save(folder/'scored.json',dict(result=row,worker=tag,lane=lane,
                     started=start,finished=time.time(),attempt=attempt.name))
                print(utc(),'scored',arm,eid,flush=True)
            except Exception as exc:
                detail = dict(utc=utc(),error=type(exc).__name__,start=start,end=time.time(),
                              worker=tag,lane=lane,frame=episode.trace.frame if episode else None)
                retry = isolation.record_interruption(out,attempt,exc,detail)
                print(utc(),'interrupted',arm,eid,type(exc).__name__,retry,flush=True)
                traceback.print_tb(exc.__traceback__)
        finally:
            try:
                if agent is not None:
                    agent.abort()
            finally:
                nav.release()


