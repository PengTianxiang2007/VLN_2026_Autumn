"""An extra resident pair takes unclaimed work from the least advanced active queue."""
import csv
import fcntl
import os
from pathlib import Path
import signal
import sys
import time
from types import SimpleNamespace

HERE=Path(__file__).resolve().parent
RUN=HERE.parent
ROOT=RUN.parents[3]
sys.path.insert(0,str(ROOT))
from scripts import run_codex_branch as pipeline
from scripts.evo_workers import claim, digest, enter, resident, save, utc

OUT=ROOT/'outputs'/RUN.relative_to(ROOT/'experiments')
AUX=OUT/'overnight'
IDS=(RUN/'v1/episodes.txt').read_text().split()


def choose():
    candidates=[]
    for variant in pipeline.VARIANTS:
        out=OUT/variant
        if (out/'halt.json').exists():
            continue
        s=pipeline.shared.read(out/'status.json')
        if s['phase']!='running' or not Path('/proc',str(s['pid'])).exists():
            continue
        with (RUN/variant/'paired.csv').open()as f:
            seen={r['episode']for r in csv.DictReader(f)}
        todo=[i for i in IDS if i not in seen and i not in s['exhausted']]
        if len(todo)>=5:
            candidates.append((len(seen),variant,todo))
    for _,variant,todo in sorted(candidates):
        # Leave the end of each queue to its primary dispatcher.
        for eid in todo[:-3]:
            yield variant,eid


def main():
    os.umask(0o077)
    args=SimpleNamespace(gpu=6,qwen_gpu=7,expert='streamvln',worker='--worker' in sys.argv)
    if not args.worker:
        cards=pipeline.shared.idle_cards()
        if not {6,7}<=cards.keys() or cards[7][1]<36500:
            raise SystemExit('No idle assist pair')
    enter(Path(__file__).resolve(),args)
    tag='assist-6-7-'+str(time.time_ns())
    work=AUX/tag
    work.mkdir()
    for v in pipeline.VARIANTS:
        assert IDS==(RUN/v/'episodes.txt').read_text().split()
        systems=pipeline.register(RUN/v,OUT/v,IDS)
    cfg=SimpleNamespace(mode='online',seed=100,budget=500,max_interventions=3)
    save(work/'launch.json',dict(utc=utc(),tag=tag,pid=os.getpid(),gpu=6,qwen_gpu=7,
          source=digest(Path(__file__)),runs={v:digest(OUT/v/'launch.json') for v in pipeline.VARIANTS}))
    save(AUX/'assist.json',dict(worker=tag,pid=os.getpid(),utc=utc()))
    with resident(args,IDS,work,seed=100,budget=500)as (world,expert,update), \
            pipeline.resident_mdw(7,work,systems)as local,pipeline.server(work)as api:
        while not (AUX/'drain.json').exists():
            for variant,eid in choose():
                out=OUT/variant
                folder=out/'episodes'/eid
                with claim(folder) as available:
                    if not available or (out/'halt.json').exists():
                        continue
                    if len(list(folder.glob('attempt-*/failure.json')))>=pipeline.shared.EPISODE_ATTEMPTS:
                        continue
                    attempt=folder/f'attempt-{time.time_ns()}'
                    attempt.mkdir()
                    start=time.time()
                    update('running',variant=variant,episode=eid,attempt=attempt.name)
                    save(attempt/'start.json',dict(start=start,utc=utc(),worker=tag,gpu=6,qwen_gpu=7,pid=os.getpid()))
                    print(utc(),'claim',variant,eid,flush=True)
                    ep=None
                    try:
                        agent=pipeline.CodexAgent(api,variant)
                        ep=pipeline.ParallelBranchEpisode(attempt,world(eid),expert,local,agent,cfg)
                        ep.version='codex_branch_'+variant
                        row=ep.run()
                        if (row['episode_id'],row['seed'],row['expert'])!=(eid,100,'streamvln'):
                            raise RuntimeError('Scored identity mismatch')
                        if (folder/'scored.json').exists():
                            raise RuntimeError('Duplicate score under active lock')
                        save(folder/'scored.json',dict(result=row,worker=tag,started=start,finished=time.time(),attempt=attempt.name))
                        print(utc(),'scored',variant,eid,row['steps'],row['takeovers'],flush=True)
                    except Exception as exc:
                        detail=dict(utc=utc(),error=type(exc).__name__,start=start,end=time.time(),worker=tag,
                                   frame=ep.trace.frame if ep is not None else None)
                        if isinstance(exc,pipeline.CodexFailure):
                            detail['reason']=str(exc)
                        save(attempt/'failure.json',detail)
                        raise
                    break
            else:
                return


if __name__=='__main__':
    main()
