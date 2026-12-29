"""One visual route-stage check with four mutually exclusive hypotheses."""
import urllib.request,urllib.error,math,time,json,os,sys
import concurrent.futures as cf
from queue import Queue,Empty
from inputs import sp,examples,base,windows
from probe import spread
from plan import HERE,ROOT,OUT,sha,read,now

STAGE="""An indoor robot has walked part or all of a route. You are given the original instruction and ordered front camera views from start to its current position. Judge actual motion through the visible rooms in sequence; later parts of the instruction may still be ahead. Allow small alignment turns. Select the best description now:
A. On the intended route, still more than three metres of walking to go to the final goal.
B. At the destination or within three metres of it, even if slightly past it or turned away.
C. Went into the wrong branch or room, reversed incorrectly, or got stuck.
D. Passed a required turn or the final destination and kept moving away.
Return exactly one letter: A, B, C or D."""

def stage(c,image,url,log,t,ids):
    assert len(ids)<=8 and ids==sorted(set(ids)) and ids[-1]==t and ids[0]>=0
    items=[dict(type='text',text='Navigation instruction: '+c['instruction'])]
    for j in ids:
        img=image(ROOT/c['capture']/f'{j:04d}.png')
        items.extend([dict(type='text',text='Frame '+str(j)),dict(type='image_url',image_url=dict(url=img))])
    body=dict(model=base.MODEL,max_tokens=1,temperature=0,seed=2,logprobs=True,top_logprobs=20,
              allowed_token_ids=[32,33,34,35],chat_template_kwargs={'enable_thinking':False},
              messages=[dict(role='system',content=STAGE),dict(role='user',content=items)])
    req=urllib.request.Request(url,json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    http=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for attempt in range(3):
        tick=time.monotonic()
        info=dict(job='stage',end=t,time=now(),ids=ids,attempt=attempt)
        try:
            with http.open(req,timeout=180) as resp:ans=json.load(resp)
            choice=ans['choices'][0]
            assert choice['message']['content'] in list('ABCD')
            scores={v['token']:v['logprob'] for v in choice['logprobs']['content'][0]['top_logprobs']}
            floor=min(scores.values())
            values=[scores.get(z,floor) for z in 'ABCD']
            assert all(map(math.isfinite,values))
            base.log(log,dict(info,lp=values,floor=floor,usage=ans['usage'],seconds=time.monotonic()-tick))
            return dict(t=t,lp=values)
        except Exception as exc:
            base.log(log,dict(info,error=str(exc),seconds=time.monotonic()-tick))
            if attempt==2:raise
            time.sleep(2)

def due(a,t,stop,prior):
    last=prior[-1]['t'] if prior else 0
    return stop or a[last:t].count(1)>=12 or t-last>=24

def run(group):
    items,image,_=examples(group)
    folder=OUT/'stage'/group
    folder.mkdir(exist_ok=True,parents=True)
    ports=read(OUT/'ports.json' if os.environ.get('EVO_ALL') else sp.PREV/'ports.json')
    script=HERE/'stage.py'
    if not (folder/script.name).is_file():(folder/script.name).write_bytes(script.read_bytes())
    assert sha(script)==sha(folder/script.name)
    queue=Queue()
    for k in items:
        if not (folder/(k+'.json')).exists():queue.put(k)
    def worker(card,url):
        while True:
            try:k=queue.get_nowait()
            except Empty:return
            c=items[k]
            log=folder/(k+'.jsonl')
            if log.exists():log.rename(log.with_suffix('.partial.'+str(time.time_ns())))
            tick=time.monotonic()
            observations=[]
            for _,t,stop in windows(c['actions']):
                a=c['actions'][:t]
                if due(a,t,stop,observations):
                    observations.append(stage(c,image,url,log,t,spread(a,t)))
            base.write(folder/(k+'.json'),dict(key=k,card=card,evidence=observations,elapsed=time.monotonic()-tick))
            print(f'{now()} {group} {card} {k}',flush=True)
    with cf.ThreadPoolExecutor(len(ports)*3) as pool:
        jobs=[pool.submit(worker,*args) for _ in range(3) for args in ports.items()]
        for job in cf.as_completed(jobs):job.result()
    print(now(),'complete',group)
if __name__=='__main__':
    for arg in sys.argv[1:]:run(arg)
