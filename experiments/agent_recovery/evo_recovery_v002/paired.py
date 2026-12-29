"""Offline episode-paired reporting. Nothing in this module is imported by a policy."""
from collections import defaultdict
import csv
import json
import math
import random
from statistics import mean
from itertools import product


def read(path):
    return json.loads(path.read_bytes())


def table(dest,rows):
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with dest.open('w',newline='') as f:
        w=csv.DictWriter(f,keys,lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def dump(dest,record):
    dest.write_text(json.dumps(record,ensure_ascii=False,allow_nan=False,indent=2)+'\n')


def project(p,path):
    """3-D distance and along-path progress at closest point. Earliest arc wins ties."""
    best,arc=(float('inf'),0.),0.
    for a,b in zip(path,path[1:]):
        delta=[y-x for x,y in zip(a,b)]
        d=math.dist(a,b)
        if d==0:continue
        f=max(0.,min(1.,sum((z-x)*v for z,x,v in zip(p,a,delta))/(d*d)))
        best=min(best,(math.dist(p,[x+f*v for x,v in zip(a,delta)]),arc+f*d))
        arc+=d
    assert math.isfinite(best[0])
    return best


def exact(w,l):
    n=w+l
    return min(1.,math.ldexp(sum(math.comb(n,i) for i in range(min(w,l)+1)),1-n))


def describe(rows,name):
    n=len(rows)
    if n==0:return dict(n=0)
    assert all(r[name] in (0,1) and 0<=r[name+'_spl']<=r[name]+1e-7 for r in rows)
    s=sum(r[name] for r in rows)
    return dict(n=n,success=s,sr=s/n,spl=mean(r[name+'_spl'] for r in rows))


def compare(rows,ctrl,arm,ci=False):
    n=len(rows)
    if n==0:return dict(n=0)
    assert len({(str(r['eid']),r['seed']) for r in rows})==n
    sc=defaultdict(list)
    dif=[]
    for r in rows:
        dif.append(r[arm]-r[ctrl])
        sc[r['scene']].append(dif[-1])
    win,loss=dif.count(1),dif.count(-1)
    d=[sum(g) for g in sc.values() if sum(g)]
    k=sum(abs(sum(q*t for q,t in zip(sign,d)))>=abs(win-loss) for sign in product((-1,1),repeat=len(d)))
    out=dict(n=n,control=ctrl,arm=arm,base=describe(rows,ctrl),method=describe(rows,arm),
             win=win,loss=loss,delta_sr=mean(dif),delta_spl=mean(r[arm+'_spl']-r[ctrl+'_spl'] for r in rows),
             p_episode=exact(win,loss),p_scene=k/2**len(d),scenes=len(sc),
             mean_scene_delta=mean(mean(g) for g in sc.values()))
    if ci and len(sc)>1:
        rng=random.Random(26012)
        groups=sorted((key,sum(v),len(v)) for key,v in sc.items())
        boot=[]
        for _ in range(10000):
            draw=rng.choices(groups,k=len(groups))
            boot.append(sum(g[1] for g in draw)/sum(g[2] for g in draw))
        boot.sort()
        out.update(scene_bootstrap95=[boot[249],boot[9749]])
    return out


def compact(s):
    if not s['n']:return '0'
    return f"{s['success']}/{s['n']} ({s['sr']:.1%}), SPL {s['spl']:.4f}"
