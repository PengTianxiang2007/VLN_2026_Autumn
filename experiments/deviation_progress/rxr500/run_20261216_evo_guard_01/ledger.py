"""Cross-check route and destination against an ordered observation ledger."""
import concurrent.futures as cf
import queue,sys,time,threading,os,json
from plan import HERE,OUT,read,sha,once,now
from inputs import examples,sp,base,alarms
from probe import Judge,approach
from trail import pivot

DESTINATION="""Assess a robot's proposal to stop in a house. You have the route instruction, a chronological log of what appeared in front of the robot while moving, and actual images from its approach. The log is fallible and incomplete. Verify the final area in the images. Use the order of landmarks to disambiguate similar rooms. The last view is current. Ignore camera heading at the end. Exact alignment is unnecessary; nearby on the same approach counts even if the final object is just off camera. Is the camera now in the intended destination area, within about three metres by foot? Output Yes or No."""
PATH="""These are sampled observations of an indoor robot following a spoken route. Compare only the part it could have completed so far. The chronological notes may have mistakes; check against the images. Distinguish turning to face something from going through it. A later landmark not being visible yet is normal. Is the camera still progressing along a plausible reading of the instruction, without a committed wrong exit, reversal or overshoot? Output Yes or No."""
ENDPOINT="""Judge whether a proposed STOP is successful for indoor robot navigation. These front views show the last part of the actual approach. Use the original words for the target location and the sequence of landmarks. Consider how much travel is left: a few steps and some reorientation can still count as success. Do NOT require every mentioned object in frame. Is it more likely that the robot has reached or come within three metres of the intended final place than that it is lost or stopped far away? Answer Yes or No only."""

def notes(events):
    # Preserve recent transitions and cover the remaining history at bounded cost.
    reduced=[]
    for t,text in events:
        text=' '.join(text.split())[:260]
        if not reduced or reduced[-1][1]!=text:reduced.append((t,text))
    if len(reduced)>12:
        old=reduced[:-5]
        reduced=[old[round(j*(len(old)-1)/6)] for j in range(7)]+reduced[-5:]
    return 'Observed along the way:\n'+'\n'.join('Frame %d: %s'%row for row in reduced)

def reviews(c,history,r):
    events=[]
    last=None
    count=0
    for w,b in zip(history,alarms(history,58)):
        t=w['end']
        a=c['actions'][:t]
        events.append((t,w['read']['observed']))
        if w['stop']:
            ids=approach(a,t,(2,5,8,13,20,28))
            vote=r.ask(c,ids,t,'destination',DESTINATION,notes(events))
            close=r.ask(c,approach(a,t,(1,4,8,12)),t,'endpoint',ENDPOINT,'Current frame '+str(t))
            yield dict(t=t,destination=vote,close=close)
        elif b==2 and count<3 and (last is None or a[last:].count(1)>=12):
            score=r.ask(c,pivot(a,t),t,'progress',PATH,notes(events))
            count+=1
            last=t
            yield dict(t=t,progress=score)

def batch(group):
    items,images,folder=examples(group)
    out=OUT/'ledger'/group
    out.mkdir(exist_ok=True,parents=True)
    ports=read(OUT/'ports.json' if os.environ.get('EVO_ALL') else sp.PREV/'ports.json')
    src=HERE/'ledger.py'
    if not (out/src.name).exists():(out/src.name).write_bytes(src.read_bytes())
    assert sha(src)==sha(out/src.name)
    q=queue.Queue()
    for k in items:
        if not (out/(k+'.json')).is_file():q.put(k)
    lock=threading.Lock()
    def worker(card,url):
        while True:
            try:k=q.get_nowait()
            except queue.Empty:return
            log=out/(k+'.jsonl')
            if log.exists():log.rename(log.with_suffix('.partial.'+str(time.time_ns())))
            start=time.monotonic()
            prior=read(folder/(k+'.json'))
            assert prior['key']==k
            data=list(reviews(items[k],prior['windows'],Judge(url,images,log)))
            base.write(out/(k+'.json'),dict(key=k,card=card,evidence=data,elapsed=time.monotonic()-start))
            with lock:print(now(),group,k,flush=True)
    with cf.ThreadPoolExecutor(len(ports)*3) as pool:
        jobs=[pool.submit(worker,*args) for _ in range(3) for args in ports.items()]
        for job in cf.as_completed(jobs):job.result()
    print(now(),group,'complete',len(items))
if __name__=='__main__':
    for arg in sys.argv[1:]:batch(arg)
