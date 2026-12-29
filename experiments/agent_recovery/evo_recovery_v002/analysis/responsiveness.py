"""Maximum number of future action changes given a fixed probe schedule and publication times."""
import csv
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
LEARNING=BASE/'run_20261227_59_adaptation'
sys.path[:0]=[str(ROOT),str(BASE),str(LEARNING)]
from sequential import Learner,opposite,losses_to_switch
from core.evo_turnback.choice import prefer,update,COLD
from paired import read,table,dump


def min_margin(cell,a,b):
    """a observed results of the originally preferred input and b of its alternative."""
    original=prefer(cell)
    s,n=cell[original]
    t,m=cell[opposite(original)]
    margin=(s+1)*(m+2)-(t+1)*(n+2)
    return margin-(t+1)*a-(n-s+1)*b-a*b


def can_switch(cell,a,b):
    # Equal rates elect cold.
    d=min_margin(cell,a,b)
    return d<0 if prefer(cell)==COLD else d<=0


def firsts(cell):
    greedy=losses_to_switch(cell)
    free=next(k for k in range(greedy+1) if any(can_switch(cell,k-j,j) for j in range(k+1)))
    scheduled=next(k for k in range(1,200) if can_switch(cell,k-probes(k),probes(k)))
    for k in range(1,max(greedy,scheduled)+1):
        for b in range(k+1):
            a=k-b
            z='straight'
            w=prefer(cell)
            v=opposite(w)
            data={z:{w:list(cell[w]),v:list(cell[v])}}
            update(data,[(z,w,0)]*a+[(z,v,1)]*b)
            assert can_switch(cell,a,b)==(prefer(data[z])!=w)
    return dict(initial=prefer(cell),margin=min_margin(cell,0,0),greedy=greedy,
                unrestricted=free,scheduled=scheduled,probes=probes(scheduled))


def probes(n):
    return sum(j in (2,4) or (j>4 and (j-4)%3==0) for j in range(1,n+1))


def source(n):
    folder,=BASE.glob('run_*_'+str(n)+'_*')
    assert (folder/'summary.json').exists()
    with (folder/'paired.csv').open() as f:
        return {(r['block'],r['eid']): r['ninety_plan' if n==36 else 'plan'] if int(r['physical']) else ''
                for r in csv.DictReader(f)}


def count(blocks,stage,plans,initial,order='forward',shift=0):
    teams=[Learner(initial,q) for q in ('fixed_probe','accumulate')]
    diffs=[]
    seen={k:[] for k in initial}
    for i,block in enumerate(blocks,1):
        feedback=[]
        for e in block['ids']:
            plan=plans[stage,e]
            if not plan:continue
            fixed,updated=[p.choose(plan) for p in teams]
            z=fixed['sector']
            was=prefer(initial[z])
            assert updated['sector']==z and fixed['rank']==updated['rank']
            seen[z].append((i,e))
            # The same adverse environment works for every block.
            feedback.append((z,updated['chosen'],int(updated['chosen']!=was)))
            if fixed['chosen']!=updated['chosen']:diffs.append((z,e))
        teams[1].end_batch(feedback)
    rows=[]
    for z,seq in seen.items():
        cell=initial[z]
        bound=firsts(cell)
        k=bound['scheduled']
        length=len(seq)
        prefix=length if length<k else sum(i<=seq[k-1][0] for i,e in seq)
        assert [(z,e) for i,e in seq[prefix:]]==[r for r in diffs if r[0]==z]
        rows.append(dict(stage=stage,order=order,shift=shift,sector=z,**bound,n=length,
                   probes_total=probes(length),blocks=len(blocks),after_k=prefix,
                   earliest=seq[prefix][1] if prefix<length else None,max_changed=length-prefix))
    return rows


def main(n):
    assert n in (36,55)
    cfg=read(LEARNING/'design.json')
    initial=cfg['initial']
    plans=source(n)
    assert len(plans)==300
    rows=[]
    summary={}
    for stage,blocks in cfg['order'].items():
        for direction,base in [('forward',blocks),('reverse',blocks[::-1])]:
            for k in range(len(blocks)):
                rows.extend(count(base[k:]+base[:k],stage,plans,initial,direction,k))
        summary[stage]={}
        for z in initial:
            g=[r for r in rows if (r['stage'],r['sector'])==(stage,z)]
            b=g[0]
            assert (b['order'],b['shift'])==('forward',0)
            if n==36:assert b['n']==cfg['projected'][stage][z]
            item=dict(b,low=min(q['max_changed'] for q in g),high=max(q['max_changed'] for q in g))
            summary[stage][z]=item
            print(stage,z,'min greedy/any/fixed',b['greedy'],b['unrestricted'],b['scheduled'],
                  'of',b['n'],'max changes',b['max_changed'],'other orders',item['low'],item['high'])
    if n==55:
        with (LEARNING/'paired.csv').open() as f:s=[r for r in csv.DictReader(f)]
        assert len(s)==300
        for stage,cells in summary.items():
            for z,d in cells.items():
                actual=sum(r['accumulate_arm']!=r['fixed_probe_arm'] for r in s
                    if r['block']==stage and r['sector']==z)
                assert actual<=d['max_changed']
                d['actual']=actual
        other=source(36)
        assert set(other)==set(plans)
        print('Changed plans',[(s,x) for (s,x),v in plans.items() if other[s,x]!=v])
    table(HERE/f'response{n}.csv',rows)
    dump(HERE/f'response{n}.json',summary)


if __name__=='__main__':main(int(sys.argv[1]))
