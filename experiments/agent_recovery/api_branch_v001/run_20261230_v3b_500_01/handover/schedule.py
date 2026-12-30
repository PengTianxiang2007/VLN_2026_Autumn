"""Frozen transfer dispatcher with existing compatible resident pairs preferred."""
from collections import Counter
import os
import time

from scripts import run_v3b_transfer as transfer, run_parallel_branch as shared
from scripts.evo_workers import save, utc
from prepare import GROUPS

MAX_PAIRS = transfer.MAX_PAIRS


def dispatch(args, dest, ids, *, prioritize):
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
                used={j for _,_,nav,qwen in workers.values() for j in (nav,qwen)}
                selected=prioritize(able,busy,used)
                if not selected:
                    cards=shared.idle_cards()
                    ready=[i for i,(uuid,free) in cards.items() if i not in used and i in previous
                           and previous[i][0]==uuid and min(free,previous[i][1])>=46500]
                    previous=cards
                    if len(ready)>=2:
                        group=max(able,key=lambda g:(not busy[g],0 if not busy[g] else able[g]/(busy[g]+1)))
                        qwen=max(ready,key=lambda i:cards[i][1])
                        nav=max((i for i in ready if i!=qwen),key=lambda i:cards[i][1])
                        selected=group,nav,qwen,cards[nav][0]
                if selected:
                    group,nav,qwen,uuid=selected
                    tag,item=transfer.launch(args,dest,group,nav,qwen,uuid)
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
