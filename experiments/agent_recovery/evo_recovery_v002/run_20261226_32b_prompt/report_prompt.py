"""First action analysis. Paired unit is a route, with both orientations included."""
from collections import Counter,defaultdict
from itertools import product
import math
import random
from statistics import mean,median
from probe import NEW,HERE,OUT,MODES,ACTIONS,read
from paired import table,dump

CONTRASTS=(('repeat1','empty1'),('repeat1','repeat0'),('real1','repeat1'))
LABELS=[s+str(i) for s,i in MODES]


def transform(m):
    raw=m['raw']
    top=max(raw)
    weight=[math.exp(x-top) for x in raw]
    assert len(weight)==4
    prob=weight[1]/sum(weight)
    odds=math.log(weight[1]/(weight[0]+weight[2]+weight[3]))
    return prob,odds


def inference(rows):
    d=defaultdict(list)
    for r,v in rows:d[r].append(v)
    totals=[sum(g) for g in d.values()]
    rng=random.Random(3201)
    reps=[]
    groups=sorted((name,sum(v),len(v)) for name,v in d.items())
    for _ in range(10000):
        draw=rng.choices(groups,k=len(groups))
        reps.append(sum(t[1] for t in draw)/sum(t[2] for t in draw))
    reps.sort()
    k=sum(abs(sum(s*t for s,t in zip(sign,totals)))>=abs(sum(totals))-1e-10
          for sign in product((-1,1),repeat=len(totals)))
    vals=[x for _,x in rows]
    return dict(n=len(rows),scenes=len(totals),mean=mean(vals),median=median(vals),
            positive=sum(v>0 for v in vals),negative=sum(v<0 for v in vals),
            scene_means={s:mean(x) for s,x in d.items()},scene_ci=[reps[249],reps[9749]],p=k/2**len(totals))


def summarize(rows):
    return dict(n=len(rows),first=Counter(t['initial'] for t in rows),
                no_turn_blocks=sum(t['no_turn'] for t in rows),prob=mean(t['p'] for t in rows),
                odds=mean(t['logodds'] for t in rows),mass=mean(t['mass'] for t in rows),
                minimum_mass=min(t['mass'] for t in rows),initial_mismatch=sum(t['mismatch'] for t in rows))


def main():
    rows=[]
    for r in read(NEW/'heading.json'):
        doc=read(OUT/f"episodes/episode-{r['eid']}/scored.json")
        assert (doc['eid'],doc['scene'],doc['src'],doc['seed'])==(r['eid'],r['scene'],r['src'],100)
        for st,d in doc['observations'].items():
            for name in LABELS:
                m=d['records'][name]
                assert m['header']==[151644,77091,198] and m['position']==3
                assert m['first']==doc['codes'][ACTIONS.index(m['initial'][0])]
                p,odds=transform(m)
                idx=ACTIONS.index(m['initial'][0])
                rows.append(dict(eid=r['eid'],scene=r['scene'],seed=100,src=r['src'],state=st,mode=name,
                    seconds=m['seconds'],mass=m['mass'],p=p,logodds=odds,initial=m['initial'][0],code=m['first'],
                    mismatch=int(m['first']!=doc['codes'][idx]),no_turn=int(not set(m['initial'])&{'left','right'}),
                    plan=''.join('SFLR'[ACTIONS.index(a)] for a in m['initial'])))
    assert len(rows)==82*2*6==len({(t['eid'],t['state'],t['mode']) for t in rows})
    info={'plans':len(rows),'seconds':sum(t['seconds'] for t in rows),'overall':summarize(rows)}
    for src in ['open','new']:
        block=[q for q in rows if q['src']==src]
        states=list(dict.fromkeys(t['state'] for t in block))
        assert len(states)==2
        out=info[src]={'observations':{},'paired':{}}
        for st in [*states,'mean']:
            out['observations'][st]={name:summarize([t for t in block if t['mode']==name and st in ('mean',t['state'])])
                                     for name in LABELS}
        for treatment,control in CONTRASTS:
            key=treatment+'-'+control
            group={}
            for t in block:
                if t['mode'] not in (treatment,control):continue
                group.setdefault((t['scene'],t['eid']),{})[t['state'],t['mode']]=t
            assert len(group)==41
            res=out['paired'][key]={}
            for value in ('p','logodds'):
                ds=[(scene,mean(g[(s,treatment)][value]-g[(s,control)][value] for s in states))
                   for (scene,_),g in group.items()]
                res[value]=inference(ds)
        adj=0
        for i,(p,k) in enumerate(sorted((v['p']['p'],k) for k,v in out['paired'].items())):
            adj=max(adj,min(1,p*(len(CONTRASTS)-i)))
            out['paired'][k]['p']['holm']=adj
        print(src,'conditional probability',[(k,round(v['prob'],3)) for k,v in out['observations']['mean'].items()])
        print(src,'comparisons',[(k,round(v['p']['mean'],3),v['p']['holm']) for k,v in out['paired'].items()])
    table(HERE/'probes.csv',rows)
    dump(HERE/'summary.json',info)
    print(info['overall'])


if __name__=='__main__':main()
