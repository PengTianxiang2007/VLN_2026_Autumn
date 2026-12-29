"""Oracle success counts only. Looking at all outcomes cannot identify a deployable rule."""
from collections import defaultdict
import sys
from pathlib import Path
from room import subsets,rows,transform
from paired import dump,table
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(ROOT))
from core.evo_boundary import RULES


def pool(g,key):
    bins=defaultdict(list)
    for x in g:bins[key(x)].append(x)
    return bins


def best(g,key,labels='CH'):
    return sum(max(sum(x[a] for x in bin_) for a in labels) for bin_ in pool(g,key).values())


def ceilings(g):
    sector=lambda r:r['sector']
    probe=lambda r:(r['sector'],r['forward'])
    binning=lambda r:r['beta']
    one=lambda r:0
    # Non-physical rows have identical outcomes for all choices.
    limit=max(sum(q['CH'[bits[q['beta']//15]]] for q in g) for bits in RULES)
    cap=sum(max(r['C'],r['H']) for r in g)
    val=dict(n=len(g),physical=sum(q['sector']!='fixed' for q in g),
             constant=best(g,one),binary=best(g,sector),probe=best(g,probe),switch=limit,
             angle=best(g,binning),per_item=cap,fixed3=best(g,one,'CHR'),binary3=best(g,sector,'CHR'))
    assert val['constant']<=val['binary']<=limit<=val['angle']<=cap
    assert val['binary']<=val['probe']<=cap and val['binary3']>=val['fixed3']
    val.update(gain=val['binary']-val['constant'],gain3=val['binary3']-val['fixed3'])
    return val


def compute(n):
    entries=[]
    stats={}
    for group,src in subsets(n):
        if '/' in group or group=='all':continue
        key=f'{n}/{group}'
        arms=rows(n,(group+'_' if n==52 else '')+'arms.csv')
        if n==55:arms=[q for q in arms if q['block']==group]
        called={}
        for p in arms:
            if p.get('role',p.get('arm'))!='original':continue
            token=p['initial' if n==55 else 'first']
            assert token and token[0] in 'SFLR'
            addr=(p['eid'],p.get('state','online'))
            assert addr not in called
            called[addr]=(int(token[0]=='F'),int(p['success']))
        selected=[]
        for row in src:
            q=transform(n,row)
            if q['sector']=='fixed':
                q.update(beta=0,forward=None)
                assert q['C']==q['H']==q['R']
            else:
                f,y=called[q['eid'],q['state']]
                beta=int(row['net_after_forward' if n==55 else 'angle'])
                assert (beta<=45)==(q['sector']=='straight') and y==q['C']
                q.update(beta=beta,forward=f)
            selected.append(q)
        info=ceilings(selected)
        info['omit']={b:ceilings([q for q in selected if q['scene']!=b]) for b in sorted(set(q['scene'] for q in selected))}
        omitted=[v['gain'] for v in info['omit'].values()]
        info['delete_range']=[min(omitted),max(omitted)]
        print(key,{k:v for k,v in info.items() if k!='omit'})
        for flag in (False,True):
            for (cell,f),tasks in sorted(pool(selected,lambda r:(r['sector'],r['forward'] if flag else None)).items()):
                detail=dict(group=key,level='probe' if flag else 'sector',cell=cell,forward=f,n=len(tasks),
                            **{k:sum(r[k] for r in tasks) for k in 'CHR'})
                entries.append(dict(detail,delta=detail['H']-detail['C']))
        stats[key]=info
    dump(HERE/f'ceiling{n}.json',stats)
    table(HERE/f'ceiling{n}.csv',entries)


if __name__=='__main__':
    for study in sys.argv[1:]:compute(int(study))
