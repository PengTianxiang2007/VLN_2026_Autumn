"""Single task queue for additional frozen observations."""
from plan import HERE,OUT,read,sha,now,once
from inputs import examples,sp,base
from probe import Judge,terminal
from trail import observe
import sys,queue,concurrent.futures as cf,time,threading,traceback,os

def batch(group,kind,ports):
    items,images,_=examples(group)
    folder=OUT/kind/group
    folder.mkdir(exist_ok=True,parents=True)
    manifest=folder/'manifest.json'
    sources=[HERE/'probe.py',HERE/'trail.py',HERE/'collect.py']
    config=dict(keys=sorted(items),kind=kind,group=group,code={p.name:sha(p) for p in sources})
    if not manifest.exists():
        for p in sources:(folder/p.name).write_bytes(p.read_bytes())
        once(manifest,dict(config,started=now(),ports=ports))
    assert all(read(manifest)[k]==v for k,v in config.items())
    lock=threading.Lock()
    q=queue.Queue()
    for k in items:
        if not (folder/(k+'.json')).exists():q.put(k)
    def worker(card,url):
        while True:
            try:k=q.get_nowait()
            except queue.Empty:return
            c=items[k]
            log=folder/(k+'.jsonl')
            if log.exists():log.rename(log.with_suffix('.partial.'+str(time.time_ns())))
            judge=Judge(url,images,log)
            start=time.monotonic()
            if kind=='trail':data=observe(c,judge)
            elif kind=='end':
                data=terminal(judge,c,len(c['actions'])-1) if c['actions'][-1]==0 else {}
            else:raise ValueError(kind)
            base.write(folder/(k+'.json'),dict(key=k,evidence=data,card=card,elapsed=time.monotonic()-start))
            with lock:print(now(),group,kind,card,k,flush=True)
    with cf.ThreadPoolExecutor(len(ports)*3) as pool:
        jobs=[pool.submit(worker,*args) for _ in range(3) for args in ports.items()]
        for job in cf.as_completed(jobs):job.result()
    assert all((folder/(k+'.json')).exists() for k in items)
    print(now(),'complete',group,kind,len(items),flush=True)
if __name__=='__main__':
    ports=read(OUT/'ports.json' if os.environ.get('EVO_ALL') else sp.PREV/'ports.json')
    for task in sys.argv[1:]:batch(*task.split('/'),ports)
