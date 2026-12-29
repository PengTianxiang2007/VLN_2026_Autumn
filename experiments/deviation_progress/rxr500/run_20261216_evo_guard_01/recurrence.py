"""Forward-attempt and relative revisit evidence from front RGB, no odometry."""
import base64,io,sys,concurrent.futures as cf
from functools import lru_cache
import numpy as np
from PIL import Image
from plan import ROOT,HERE,OUT,sha,once,now,read
from inputs import examples,windows,base

def watch(actions,thumb):
    memory=[]
    steps=0
    for start,t,stop in windows(actions):
        moves=[j for j in range(start,t) if actions[j]==1]
        if not moves:continue
        steps+=len(moves)
        # Last forward attempt of this window is observable at t. A revisit
        # must be separated by at least two typical forward windows.
        j=moves[-1]
        view=thumb(j+1)
        delta=float(np.abs(view-thumb(j)).mean())
        cand=[(float(np.abs(view-x).mean()),k) for n,k,x in memory if steps-n>=10]
        diff,anchor=min(cand,default=(255,None))
        memory=(memory+[(steps,j+1,view)])[-50:]
        yield dict(t=t,view=j+1,delta=round(delta,3),revisit=round(diff,3),anchor=anchor)

def check(c,image):
    @lru_cache(3)
    def thumb(t):
        data=image(ROOT/c['capture']/f'{t:04d}.png')
        with Image.open(io.BytesIO(base64.b64decode(data.split(',')[1]))) as img:
            return np.asarray(img.convert('RGB').resize((48,36),Image.Resampling.BOX),dtype=np.float32)
    return list(watch(c['actions'],thumb))

def run(group):
    cases,image,_=examples(group)
    path=OUT/'repeat'/group
    path.mkdir(exist_ok=True,parents=True)
    src=HERE/'recurrence.py'
    if not (path/src.name).exists():(path/src.name).write_bytes(src.read_bytes())
    assert sha(path/src.name)==sha(src)
    def job(k):
        p=path/(k+'.json')
        if not p.exists():
            base.write(p,dict(key=k,evidence=check(cases[k],image)))
        return k
    with cf.ThreadPoolExecutor(3) as pool:
        for n,k in enumerate(pool.map(job,cases),1):
            if n%10==0:print(now(),group,n,flush=True)
if __name__=='__main__':
    for group in sys.argv[1:]:run(group)
