"""Resumable per-trajectory evidence collection on an explicit list of replicas."""
import sys,queue,concurrent.futures as cf,traceback,time
from inputs import examples,sp,windows
from plan import HERE,OUT,now,sha,once,read
from probe import Judge,base,terminal

def process(c,r,kind):
    if kind=='end':
        for _,t,stop in windows(c['actions']):
            if stop:return terminal(r,c,t)
        return {}
    raise ValueError(kind)

def batch(group,kind,ports):
    cases,images,_=examples(group)
    folder=OUT/kind/group
    folder.mkdir(exist_ok=True,parents=True)
    code=HERE/'probe.py'
    manifest=folder/'manifest.json'
    if not manifest.exists():
        (folder/code.name).write_bytes(code.read_bytes())
        once(manifest,dict(group=group,started=now(),keys=sorted(cases),code=sha(code),ports=ports))
    assert read(manifest)['keys']==sorted(cases) and read(manifest)['code']==sha(code)
    q=queue.Queue()
    for k in sorted(cases):
        if not (folder/(k+'.json')).exists():q.put(k)
    def worker(card,url):
        while True:
            try:k=q.get_nowait()
            except queue.Empty:return
            log=folder/(k+'.jsonl')
            if log.exists():log.rename(log.with_suffix('.partial.'+str(time.time_ns())))
            start=time.monotonic()
            judge=Judge(url,images,log)
            try:
                data=process(cases[k],judge,kind)
                base.write(folder/(k+'.json'),dict(key=k,evidence=data,card=card,elapsed=time.monotonic()-start))
                print(now(),group,kind,card,k,flush=True)
            except Exception:
                print(now(),'interrupted',card,k,flush=True)
                traceback.print_exc()
                raise
    with cf.ThreadPoolExecutor(len(ports)*3) as pool:
        jobs=[pool.submit(worker,*args) for _ in range(3) for args in ports.items()]
        for job in cf.as_completed(jobs):job.result()
    assert all((folder/(k+'.json')).exists() for k in cases)
    print(now(),'complete',group,kind,len(cases),flush=True)
if __name__=='__main__':
    group,kind=sys.argv[1:3]
    ports=read(sp.PREV/'ports.json') if len(sys.argv)==3 else read(OUT/sys.argv[3])
    batch(group,kind,ports)
