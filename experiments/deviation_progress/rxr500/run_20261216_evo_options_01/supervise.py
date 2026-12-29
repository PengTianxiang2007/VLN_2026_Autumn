"""Model-only shared observations. Validation may consume the completed prefixes of the queue."""
import concurrent.futures as cf
import threading
import time
import sys
from cohorts import OUT, SAMPLE, GUARD, HERE, ROOT, sha, now, read
from recordings import validation_case, validation, export, test
from capture import paths
from inputs import base
from final_replay import task


def jobs(group, out):
    if group == 'validation':
        for rank, ref in enumerate(read(SAMPLE)['validation_asena'],1):
            while True:
                case = validation_case(rank,ref)
                if case is not None:
                    break
                time.sleep(4)
            if case and not (out / (case['key']+'.json')).exists():
                yield case
        validation()
    elif group == 'paired':
        frozen = read(HERE/'frozen.json')
        for name,h in frozen['sources'].items():
            assert sha(ROOT/name)==h, name
        assert frozen['plan']==sha(SAMPLE)
        plan=read(SAMPLE)
        if not (HERE/'paired_sealed.json').exists():
            # Once the policies are locked, the common JSON pass may overlap
            # recording of the later paired episodes. Only completed pairs in
            # the predetermined order enter the queue. The scored labels stay
            # out of both model prompts and the dispatch order.
            valid=0
            for ref in plan['paired']:
                key=ref['episode_id']
                experts=[('asena','A'),('streamvln','S')]
                for expert,_ in experts:
                    while not paths(expert,'d',key).exists():
                        if (OUT/'native'/expert/'complete.json').is_file():
                            raise RuntimeError('Incomplete recording: '+key)
                        time.sleep(5)
                if not all(read(paths(e,'d',key))['scored'] for e,_ in experts):
                    continue
                valid+=1
                for expert,prefix in experts:
                    k=prefix+'%03d'%valid
                    c=export(ref,expert,'d',k)
                    if not (out/(k+'.json')).exists():
                        yield c
                if valid==plan['target']:
                    break
            test()
        else:
            seal=read(HERE/'paired_sealed.json')
            assert seal['plan']==frozen['plan']
            cases=[]
            for k,h in seal['front'].items():
                p=OUT/'rgb'/(k+'.json')
                assert sha(p)==h
                if not (out/(k+'.json')).exists():
                    cases.append(read(p))
            yield from sorted(cases,key=lambda c:-len(c['actions']))
    else:
        raise ValueError(group)


def run(group):
    guard = read(GUARD/'locked.json')
    for name, h in guard['sources'].items():
        assert sha(ROOT/name) == h, name
    # Keep JSON decoding and token-mask requests in different batches.
    # The visual rereads consume only the corresponding recorded prefix.
    features=['repeat']
    config = dict(guard, features=features, settings=guard['settings'][:1])
    clients = read(OUT/'ports.json')
    assert set(clients) <= set('12346') and all(s.startswith('http://127.0.0.1:') for s in clients.values())
    out = OUT/'json_pass'
    out.mkdir(exist_ok=True, parents=True)
    lock = threading.Lock()
    done = threading.Event()
    stream = iter(jobs(group,out))
    def worker(slot):
        url=clients.get(slot)
        while not url:
            if done.wait(8):
                return
            url=read(OUT/'ports.json').get(slot)
        while True:
            with lock:
                c=next(stream,None)
            if c is None:
                done.set()
                return
            assert set(c)=={'key','capture','actions','instruction'}
            try:
                k=task(c,slot,url,base.image,out,config)
                print(now(),group,'done',k,slot,flush=True)
            except Exception as exc:
                print(now(),group,'error',c['key'],slot,repr(exc),flush=True)
                # Keep the rest of the batch running. An incomplete sample
                # cannot pass the final completeness assertion.
    print(now(),group,'start',list(clients),features,flush=True)
    slots=list('12346')
    with cf.ThreadPoolExecutor(len(slots)*3) as pool:
        jobs_list=[pool.submit(worker,slot) for _ in range(3) for slot in slots]
        for job in cf.as_completed(jobs_list):
            job.result()
    seal=read(HERE/(group+'_sealed.json'))
    assert all((out/(k+'.json')).exists() for k in seal['front'])
    print(now(),group,'finished',len(seal['front']),flush=True)


if __name__=='__main__':
    run(sys.argv[1])
