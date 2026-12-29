from common import *
from lock import check
from replay import base,ReplayReader
from rest import windows
import concurrent.futures as cf,queue,urllib.request,time,traceback
from memory import Memory
from v38 import run
check()
base.times=windows
class Reader(ReplayReader):
    def __init__(self,card,url,c,log):
        # The original reader restricts its two physical slots. Initialise
        # the same HTTP client for our five explicit local endpoints.
        assert card in '12346' and url.startswith('http://127.0.0.1:')
        self.card,self.url,self.case,self.log=card,url,c,log
        self.http=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.end=-1
        self.calls=self.cached=0
        self.cache_sources={}
        self.records={}
def batch(items,folder,version=None):
    from policy import decisions
    folder.mkdir(parents=True,exist_ok=True)
    urls=read(OUT/'ports.json')
    assert set(urls)==set('12346')
    q=queue.Queue()
    for c,p in sorted(items,key=lambda x:-len(x[0]['actions'])):
        if not (folder/(c['key']+'.json')).exists():q.put((c,p))
    def worker(card):
        for _ in range(180):
            try:
                with urllib.request.urlopen(urls[card].split("/v1/")[0]+"/health",timeout=3) as resp:
                    if resp.status==200:break
            except OSError:pass
            time.sleep(2)
        else:raise RuntimeError("unavailable GPU "+card)
        while True:
            try:c,p=q.get_nowait()
            except queue.Empty:return
            k=c['key']
            log=folder/(k+'.jsonl')
            if log.exists():log.rename(log.with_suffix('.partial.'+str(time.time_ns())))
            r=Reader(card,urls[card],c,log)
            m=Memory()
            start=time.monotonic()
            observed=[]
            for w in (read(p)['windows'] if p else run(r)):
                if p:r.end=w['end']
                assert w['end']==r.end
                if version is None or version in (39,40,41,42,45,46):m.review(r,w)
                observed.append(w)
                if version is not None:w["selected_level"]=list(decisions(observed,version))[-1]
                base.log(log,dict(window=w))
            assert [(w['start'],w['end'],w['stop']) for w in observed]==list(windows(c['actions']))
            base.write(folder/(k+'.json'),dict(key=k,windows=observed,card=card,calls=r.calls,elapsed=time.monotonic()-start,ended=stamp()))
            print(stamp(),card,k,r.calls,flush=True)
    with cf.ThreadPoolExecutor(15) as pool:
        jobs=[pool.submit(worker,card) for i in range(3) for card in urls]
        for job in cf.as_completed(jobs):job.result()
if __name__=='__main__':
    cases=list(dev())
    assert len({c['key'] for c,p in cases})==200
    batch(cases,OUT/'dev')
