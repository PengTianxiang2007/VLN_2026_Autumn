"""Run the sealed V3-B transfer cohorts on a shared pool of resident GPU pairs."""
import argparse
from collections import Counter
import fcntl
from functools import partial
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.evo_recovery.codex_branch import EFFORT, LAUNCHER, MODEL, server
from core.evo_recovery.prompt_branch import EXPLICIT, PromptAgent, PromptEpisode
from core.evo_recovery.service import terminate
from core.paths import model_environment, model_python, model_root
from scripts import run_codex_branch as native
from scripts import run_parallel_branch as shared
from scripts.evo_workers import digest, freeze, save, utc
from scripts.run_branch_recovery import configuration, scoring_sources

SCRIPT = Path(__file__).resolve()
GROUPS = {'asena_open100': ('asenavln', 'opennav100', 100),
          'stream_rxr150': ('streamvln', 'rxr', 150),
          'asena_rxr150': ('asenavln', 'rxr', 150)}
SOURCE = 'e26534677629bbbfb746a1ff922a883cc3ba92bd35813436bf1ae9bb621391e0'
MAX_PAIRS = 4


def register(run, out):
    cfg = shared.read(run/'candidate.json')
    expert, benchmark, size = GROUPS[run.name]
    ids = (run/'episodes.txt').read_text().split()
    ref = shared.read(run/'native.json')
    shared.check_native_budget(ref)
    original = run.parent/'source_b.json'
    if digest(original) != SOURCE:
        raise ValueError('Unexpected B source manifest')
    src = shared.read(original)
    p = src['protocol']
    prompt_path = run.parent/'b.md'
    frozen = next(v for k,v in src['snapshot'].items() if k.endswith('/prompts/b.md'))
    if not (cfg['prompt']=='b' and cfg['tier']==p['service_tier']=='default'
            and digest(prompt_path)==cfg['prompt_sha256']==frozen
            and digest(run/'native.json')==cfg['reference_sha256']
            and digest(run/'episodes.txt')==cfg['ids_sha256']
            and (cfg['expert'],cfg['benchmark'],cfg['n'])==(expert,benchmark,size)
            and (ref['expert'],ref['benchmark'],ref['seed'],ref['budget'])==(expert,benchmark,100,500)
            and list(ref['episodes'])==ids and len(set(ids))==len(ids)==size
            and digest(ROOT/ref['source'])==ref['source_sha256']):
        raise ValueError('Unverified cohort, prompt or reference')
    if not (p['tools']==EXPLICIT and p['threads']==native.STAGES['v3'] and
            (p['model'],p['effort'],p['launcher_sha256'])==(MODEL,EFFORT,digest(LAUNCHER))):
        raise ValueError('Native model, tools or launcher changed')
    scoring = scoring_sources()
    for rel, expected in src['snapshot'].items():
        if rel.startswith('core/evo_recovery/') and digest(ROOT/rel)!=scoring.get(rel, expected):
            raise ValueError('V3-B runtime changed: '+rel)
    _, systems, files = configuration()
    files.extend([SCRIPT,native.SCRIPT,shared.SCRIPT,original,prompt_path,run.parent/'prepare.py',
                  run.parent/'start.sh',run/'candidate.json',run/'episodes.txt',run/'native.json',
                  ROOT/'backbone/streamvln/config/vln_rxr.yaml',
                  ROOT/'backbone/streamvln/streamvln/rxr_dataset.py'])
    if expert=='asenavln':
        files += [ROOT/'backbone/asenavln'/name for name in ('rsi.py','evaluation.py','vlnverse/adapter.py')]
    protocol = dict(p,ids=ids,benchmark=benchmark,expert=expert,controller='codex_v3b_'+run.name,
                    source_b=SOURCE,workers='dynamic',max_pairs_across_cohorts=MAX_PAIRS)
    freeze(out, files, protocol)
    return ids, systems, p['navigation_prompts']


def run_worker(args, run, out):
    ids, systems, prompts = register(run, out)
    args.expert, benchmark, _ = GROUPS[run.name]
    return native.worker(args, run, out, ids, systems, benchmark=benchmark,
                         episode_type=PromptEpisode, make_agent=lambda api,_:PromptAgent(api,prompts),
                         open_server=partial(server,tier='default',base=prompts['base'],specs=EXPLICIT))


def launch(args, dest, group, nav, qwen, uuid):
    expert = GROUPS[group][0]
    tag = f'{nav}-{qwen}-{time.time_ns()}'
    work = dest/group/'workers'/tag
    work.mkdir()
    env = model_environment(expert, nav)
    env['CUDA_VISIBLE_DEVICES'] = uuid
    if expert=='asenavln':
        env['TRITON_CACHE_DIR'] = str(Path(env['XDG_CACHE_HOME'])/'triton')
    cmd = [str(model_python(expert)), '-Bu', str(SCRIPT), '--root',str(args.root),
           '--group',group,'--worker',tag,'--gpu',str(nav),'--qwen-gpu',str(qwen)]
    with (work/'worker.log').open('xb') as log:
        proc = subprocess.Popen(cmd, cwd=model_root(expert), env=env, stdin=subprocess.PIPE,
                                stdout=log, stderr=subprocess.STDOUT, text=True)
    proc.stdin.write(group+'\n')
    proc.stdin.close()
    print(utc(),'launch',group,tag,proc.pid,flush=True)
    return tag,(proc, group,nav,qwen)


def dispatch(args, dest, ids):
    workers, previous, last = {}, {}, None
    errors,stalled,progress = Counter(),Counter(),Counter()
    start = time.time()
    try:
        while True:
            for tag,(proc,group,_,_) in list(workers.items()):
                if proc.poll() is None:
                    continue
                print(utc(),'exit',group,tag,proc.returncode,flush=True)
                if proc.returncode:
                    errors[group]+=1
                    stalled[group]+=1
                del workers[tag]
            busy = Counter(w[1] for w in workers.values())
            blocked = (dest/'halt.json').exists() or any((dest/k/'halt.json').exists() for k in GROUPS)
            able, status = {}, {}
            for group in GROUPS:
                run,out = args.root/group,dest/group
                # All reporting is serial in this dispatcher. Workers never read scores.
                shared.BASE = run/'native.json'
                summary = shared.report(run,out,ids[group])
                n = summary['scored']
                if n>progress[group]:
                    stalled[group]=0
                    progress[group]=n
                fails=Counter(t['episode'] for t in summary['technical_interruptions'])
                exhausted=[i for i,m in fails.items() if m>=shared.EPISODE_ATTEMPTS
                           and not (out/'episodes'/i/'scored.json').is_file()]
                left = len(ids[group])-n-len(exhausted)
                stopped = blocked or stalled[group]>=shared.MAX_STALLED_EXITS
                if left>busy[group] and not stopped:
                    able[group]=left
                phase=('running' if busy[group] else 'complete' if n==len(ids[group])
                       else 'interrupted' if stopped or not left else 'waiting_for_idle_pair')
                status[group]=dict(phase=phase,scored=n,total=len(ids[group]),worker_errors=errors[group],
                                   stalled_exits=stalled[group],exhausted=exhausted)
            if able and len(workers)<MAX_PAIRS:
                cards=shared.idle_cards()
                used={j for _,_,nav,qwen in workers.values() for j in (nav,qwen)}
                # A shared host may hide other containers' processes from nvidia-smi.
                ready=[i for i,(uuid,free) in cards.items() if i not in used and i in previous
                       and previous[i][0]==uuid and min(free,previous[i][1])>=46500]
                previous=cards
                if len(ready)>=2:
                    group=max(able,key=lambda g:(not busy[g],0 if not busy[g] else able[g]/(busy[g]+1)))
                    qwen=max(ready,key=lambda i:cards[i][1])
                    nav=max((i for i in ready if i!=qwen),key=lambda i:cards[i][1])
                    tag,item=launch(args,dest,group,nav,qwen,cards[nav][0])
                    workers[tag]=item
                    status[group]['phase']='running'
            else:
                previous={}
            now=utc()
            for group,s in status.items():
                s.update(utc=now,started=start,elapsed=round(time.time()-start,2),pid=os.getpid(),
                         active={tag:p.pid for tag,(p,g,_,_) in workers.items() if g==group})
                save(dest/group/'status.json',s)
            done=all(s['phase']=='complete' for s in status.values())
            phase='complete' if done else 'interrupted' if not workers and not able else 'running' if workers else 'waiting_for_idle_pair'
            state=dict(utc=now,pid=os.getpid(),phase=phase,started=start,elapsed=round(time.time()-start,2),
                       scored=sum(s['scored'] for s in status.values()),total=sum(len(t) for t in ids.values()),
                       groups=status)
            save(dest/'status.json',state)
            current=(phase,state['scored'],tuple(workers))
            if current!=last:
                print(now,current,flush=True)
                last=current
            if phase in ('complete','interrupted'):
                return int(not done)
            time.sleep(8 if able else 5)
    finally:
        for proc,_,_,_ in workers.values():
            if proc.poll() is None:
                proc.terminate()
        for proc,_,_,_ in workers.values():
            proc.wait()


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--group',choices=GROUPS)
    parser.add_argument('--worker')
    parser.add_argument('--gpu',type=int)
    parser.add_argument('--qwen-gpu',type=int)
    args=parser.parse_args()
    signal.signal(signal.SIGTERM,terminate)
    signal.signal(signal.SIGINT,terminate)
    args.root=args.root.resolve()
    dest=ROOT/'outputs'/args.root.relative_to(ROOT/'experiments')
    if args.worker:
        return run_worker(args,args.root/args.group,dest/args.group)
    dest.mkdir(parents=True,exist_ok=True)
    with (dest/'dispatcher.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        ids={}
        for group in GROUPS:
            ids[group],_,_=register(args.root/group,dest/group)
            for label in ('workers','episodes'):
                (dest/group/label).mkdir(exist_ok=True)
        if ids['stream_rxr150']!=ids['asena_rxr150']:
            raise ValueError('RxR-F IDs differ')
        return dispatch(args,dest,ids)


if __name__=='__main__':
    sys.exit(main())
