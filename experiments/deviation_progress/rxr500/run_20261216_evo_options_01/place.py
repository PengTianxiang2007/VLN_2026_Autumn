"""Two independent readings of a proposed STOP, retrieving old reference views."""
import concurrent.futures as cf
import json
import re
import sys
import time
from threading import Lock

from cohorts import HERE, OUT, ROOT, read, sha, now
from inputs import base, examples
from probe import Judge, approach
from trail import pivot

MATCH = """You see the camera of a walking robot. It proposes to stop now. The original instruction is authoritative. Old images are sampled, so do not assume an omitted step was skipped. Identify the final room, object instance and spatial relation. Use the earlier views and actual approach to tell similar objects and opposite sides of doors apart. A visible landmark alone is not proof that the robot is close to it. A landmark just out of view may be nearby. Allow ordinary navigation imprecision, up to about three metres of walking. Has the camera reached the intended stopping area? Return Yes or No."""

REMAINS = """Consider whether a navigation robot proposing to stop is still far away. Look for actual evidence of an entrance that must still be crossed, a different room, the wrong floor, a missed turn that requires returning, or continuing far past a target. A final turn in place, a few steps or an object just outside the image are acceptable. The old images are sparse. Do not infer a missing step from a missing photograph. Would the robot have to walk more than three metres from the last view to reach the intended stopping point? Return Yes or No."""

IGNORE = set("""a about across after again ahead all along also and another are around as at away back be before behind beside between by can continue could directly end enter face facing first for from front further get go going has have in inside into is it it's just keep last left little look make move moving next of on once one only opposite out past pass right see side slightly some stand standing start stay step steps stop straight take that the their then there this through to towards turn until up wait walk walking was when where which will with you your""".split())


def terms(text):
    return {w for w in re.findall('[a-z]+', text.lower()) if len(w)>2 and w not in IGNORE}


def references(instruction, actions, history):
    """Keep the final approach plus distinct earlier appearances of the goal."""
    end = len(actions)
    assert history[-1]['stop'] and history[-1]['end'] == end
    goal = terms(' '.join(instruction.split()[-24:]))
    ids = set(approach(actions,end,(2,6,12)))
    ranked = []
    for w in history[:-1]:
        observed = terms(w['read']['observed'])
        overlap = len(observed & goal)
        if overlap:
            ranked.append((overlap / max(1, len(observed)) ** .5, w['end']))
    for _,t in sorted(ranked,reverse=True):
        if len(ids)>=7:
            break
        if min(abs(t-i) for i in ids)>=4:
            ids.add(t)
    remaining = set(pivot(actions,end)) - ids
    while len(ids)<8 and remaining:
        k = max(remaining,key=lambda t:(min(abs(i-t) for i in ids),t))
        remaining.remove(k)
        ids.add(k)
    assert min(ids)>=0 and max(ids)==end
    return sorted(ids)


def prompt_pair(c, history, ask):
    w = history[-1]
    if not w['stop']:
        return {}
    t = w['end']
    a = c['actions'][:t]
    assert len(a)==t and 0 not in a
    ctx = 'STOP proposed at frame %d. Ordered front camera samples.' % t
    match = ask(references(c['instruction'],a,history), t,'match',MATCH,ctx)
    missing = -ask(pivot(a,t),t,'remaining',REMAINS,ctx)
    return dict(t=t, match=match, remaining=missing)


def stream(group):
    if group in ('dev','a','b'):
        cases, image, source = examples(group)
        for k,c in cases.items():
            yield c,image,source / (k + '.json')
    else:
        if group == 'paired':
            frozen=read(HERE/'frozen.json')
            assert frozen['sources'][str((HERE/'place.py').relative_to(ROOT))]==sha(HERE/'place.py')
        for k in read(HERE/(group+'_sealed.json'))['front']:
            yield read(OUT/'rgb'/(k+'.json')),base.image,OUT/'readings'/(k+'.json')


def batch(group, threads=1):
    dest=OUT/'place'/group
    dest.mkdir(exist_ok=True,parents=True)
    copy=dest/'place.py'
    if not copy.exists():
        copy.write_bytes((HERE/'place.py').read_bytes())
    assert sha(copy)==sha(HERE/'place.py')
    clients=read(OUT/'ports.json')
    source=iter(stream(group))
    mutex=Lock()
    def worker(slot,url):
        while True:
            with mutex:
                bundle=next(source,None)
            if bundle is None:
                return
            c,image,src=bundle
            key=c['key']
            result=dest/(key+'.json')
            if result.exists():
                continue
            log=dest/(key+'.jsonl')
            if log.exists():
                log.rename(log.with_suffix('.partial.'+str(time.time_ns())))
            judge=Judge(url,image,log)
            def ask(*args):
                return judge.ask(c,*args)
            rec=read(src)
            assert rec['key']==key
            evidence=prompt_pair(c,rec['windows'],ask)
            base.write(result,dict(key=key,slot=slot,evidence=evidence))
            print(now(),group,key,slot,flush=True)
    with cf.ThreadPoolExecutor(len(clients)*threads) as pool:
        jobs=[pool.submit(worker,*pair) for _ in range(threads) for pair in clients.items()]
        for job in cf.as_completed(jobs):
            job.result()
    print(now(),'complete',group,flush=True)


if __name__=='__main__':
    for group in sys.argv[1:]:
        batch(group)
