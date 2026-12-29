"""Offline uncertainty after one randomly assigned observation per handoff.
The fixed-task sharp null is stronger than a null about the mean or transfer.
"""
import sys, csv, json, math
from itertools import product
from hashlib import sha256
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
STUDY=BASE/'run_20261227_60_learn_boundary'
sys.path[:0]=[str(BASE.parents[2]),str(BASE)]
from core import evo_boundary as rule
from paired import dump,table,read

RULES=np.asarray(sorted(rule.RULES,key=lambda z:(sum(z),z)),dtype=np.int32)
MANUAL=np.array([int(b<=45) for b in rule.ANGLES])
COUNT=99999
SEED=260927

def tag(bits):
    return ''.join('CH'[int(x)] for x in bits)

def winner(bank):
    values=bank@RULES.T
    highest=values.max(axis=1)
    gap=highest-np.maximum(0,bank.sum(axis=1))
    return RULES[values.argmax(axis=1)],gap

def replay(groups,tickets,check=False):
    """Each row of the ticket matrix induces a fresh adaptive training history."""
    b=np.zeros((len(tickets),13),dtype=np.int32)
    offset=0
    for k,(bins,labels) in enumerate(groups):
        n=len(bins)
        old=winner(b)[0][:,bins]
        current=tickets[:,offset:offset+n]
        swap=current<(3 if k==0 else 2)
        h=old^swap
        p6=3 if k==0 else np.where(swap,2,4)
        bit=2*labels[None,:]-1
        delta=(2*h-1)*bit*(12//p6)
        nxt=b+delta.astype(np.int32)@np.eye(13,dtype=np.int32)[bins]
        if check:
            for i in range(len(b)):
                obs=[]
                for j,bin_id in enumerate(bins):
                    angle=int(15*bin_id)
                    arm,p=rule.draw(b[i].tolist(),angle,first=k==0,ticket=int(current[i,j]))
                    assert arm==(rule.WARM if h[i,j] else rule.COLD)
                    obs.append((angle,arm,p,int(labels[j])))
                assert rule.update(b[i].tolist(),obs)==nxt[i].tolist()
        b=nxt
        offset+=n
    assert offset==tickets.shape[1]
    return b,winner(b)[1]

def interval(angles,stages,observed,ys,bank,policy):
    """Return totals in successes, including the direct missing-outcome bounds."""
    delta=policy-MANUAL
    f=delta[angles]
    # Missing arm success is in {0,1}. Bounds below hold for each candidate separately.
    signs=f*(2*observed-1)
    lo=int(np.sum(np.minimum(signs*ys,signs*(ys-1))))
    hi=int(np.sum(np.maximum(signs*ys,signs*(ys-1))))
    count=int(np.sum(f!=0))
    assert hi-lo==count
    # Only differing tasks can contribute noise. Conditional ranges are 2 or 9/4.
    square=float(np.sum((f*np.where(stages==0,2.,2.25))**2))
    radius=math.sqrt(.5*square*math.log(2*25/.05))
    est=float(delta@bank)/4
    left=max(est-radius,lo)
    right=min(est+radius,hi)
    return dict(policy=tag(policy),support=count,estimated_gain=est,possible_low=lo,
                possible_high=hi,half_width=radius,low=left if left<=right else None,
                high=right if left<=right else None,incompatible=int(left>right))

def check():
    assert len(set(map(tuple,RULES)))==26 and any(np.array_equal(v,MANUAL) for v in RULES)
    groups=[(np.array([b]),np.array([y])) for b,y in ((0,1),(2,0),(12,1),(3,0))]
    tickets=np.array(list(product(range(6),repeat=4)))
    bank,_=replay(groups,tickets,check=True)
    assert bank.shape==(1296,13)
    for b in bank[::41]:
        z=winner(b[None,:])[0][0]
        assert [rule.WARM if v else rule.COLD for v in z]==rule.fit(b.tolist())
    # An actual completion of the missing bits must attain either endpoint.
    theta=np.array([0,1,4,11])
    stage=np.arange(4)
    observed=np.array([0,1,0,1])
    y=np.array([1,1,0,0])
    for v in RULES:
        d=interval(theta,stage,observed,y,bank[0],v)
        totals=[sum((v[theta]-MANUAL[theta])*(2*observed-1)*(y-np.array(m)))
                for m in product((0,1),repeat=4)]
        assert (d['possible_low'],d['possible_high'])==(min(totals),max(totals))
    print('all 1296 four-ticket streams matched core; 26 sharp bound pairs attained')

def main(seal):
    f=STUDY/'decisions.json'
    assert sha256(f.read_bytes()).hexdigest()==seal
    published=read(f)
    logged=list(csv.DictReader((STUDY/'paired.csv').open()))
    assert len(logged)==len(set(r['eid'] for r in logged))==234
    def vec(key):
        return np.array([int(row[key]) for row in logged])
    ticks=vec('ticket')
    stage=vec('stage')
    angle=vec('angle')
    assert np.all(angle%15==0) and np.all(np.diff(stage)>=0) and np.all((0<=ticks)&(ticks<=5))
    cells=angle//15
    h=np.array([int(q['arm']==rule.WARM) for q in logged])
    y=vec('chosen')
    groups=[(cells[stage==k],y[stage==k]) for k in range(4)]
    b,T=replay(groups,ticks[None,:],check=True)
    assert b[0].tolist()==published['state']
    z=winner(b)[0][0]
    assert rule.fit(b[0].tolist())==published['choices'][4]
    rng=np.random.default_rng(SEED)
    drawn=[]
    for start in range(0,COUNT,1000):
        m=min(1000,COUNT-start)
        u=rng.integers(0,6,(m,len(logged)),dtype='int32')
        drawn.append(replay(groups,u)[1])
    null=np.concatenate(drawn)
    assert null.shape==(COUNT,)
    successes=int(np.count_nonzero(null>=T[0]))
    rows=[]
    for policy in RULES:
        d=interval(cells,stage,h,y,b[0],policy)
        d['g4']=int(np.array_equal(z,policy))
        rows.append(d)
    selected,=[q for q in rows if q['g4']]
    result=dict(seal=seal,seed=SEED,n=len(logged),stages=[len(v[0]) for v in groups],
                rule45=tag(MANUAL),all_h=int(b[0].sum()),published_score=int(b[0]@z),
                stat=int(T[0]),null_draws=COUNT,ge=successes,p=(successes+1)/(COUNT+1),
                quantiles=[float(x) for x in np.quantile(null,[.05,.5,.95])],selected=selected,
                incompatible=sum(q['incompatible'] for q in rows),
                numpy=np.__version__,notice='conditional on fixed endpoints and independent tickets')
    print(json.dumps(result,ensure_ascii=False))
    table(HERE/'boundary_intervals.csv',rows)
    dump(HERE/'boundary_uncertainty.json',result)
if __name__=='__main__':
    if sys.argv[1]=='--check':check()
    else:main(sys.argv[1])
