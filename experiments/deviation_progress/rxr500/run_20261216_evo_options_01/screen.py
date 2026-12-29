"""Screen on OpenNav first, then compare transfer on validation summaries."""
import argparse
from collections import defaultdict
from cohorts import HERE
from data_options import examples_for
from meter import describe, save_csv
from stability import totals
from choices import candidates, BASELINES, alarm, requirements


def assess(dataset, profiles):
    out=[]
    for name,p in profiles:
        scored=[describe(i,h,[alarm(x,p) for x in seq]) for i,h,seq in dataset]
        stats=totals(scored)
        out.append(dict(id=name,**p,**stats,features=' '.join(sorted(requirements(p)))))
    return out


def compare(groups,place=False,tag='initial',profiles=None):
    profiles = list(candidates(place) if profiles is None else profiles)
    rows=[]
    admissible=defaultdict(set)
    for group in ['dev']+list(groups):
        examples=examples_for(group,place)
        for expert in sorted({i['expert'] for i,h,s in examples}):
            subset=[r for r in examples if r[0]['expert']==expert]
            choices=[(n,p) for n,p in profiles if group=='dev' or n in admissible[expert] or n in BASELINES]
            results=assess(subset,choices)
            for r in results:
                if group=='dev' and r['meets_limit'] and r['recall']>=.5:
                    admissible[expert].add(r['id'])
                rows.append(dict(batch=group,expert=expert,**r))
            winners=[r for r in results if r['rate']<.15]
            print(group,expert,len(results),'tested', len(winners),'below 15%')
            for x in sorted(winners,key=lambda r:(-r['hit'],-r['early_hit'],r['alert']))[:5]:
                print(x['id'],x['motion'],x['end'],x['hit'],x['alert'],x['early_hit'],x['early_alert'])
    save_csv(HERE/(tag+'.csv'),rows)
    return rows


def rank(rows,expert):
    buckets=defaultdict(dict)
    for x in rows:
        if x['expert']==expert:
            buckets[x['id']][x['batch']]=x
    names=['a','b'] if expert=='streamvln' else ['validation']
    ranks=[]
    for name,all_rows in buckets.items():
        if not all(k in all_rows for k in names):
            continue
        dev=all_rows['dev']
        trial=[all_rows[k] for k in names]
        fail=sum(r['fail'] for r in trial)
        success=sum(r['success'] for r in trial)
        fail_hit=sum(r['hit'] for r in trial)
        alerts=sum(r['alert'] for r in trial)
        ranks.append(dict(id=name,expert=expert,move=dev['motion'],end=dev['end'],
            dev_hit=dev['hit'],dev_alert=dev['alert'],dev_early=dev['early_hit'],dev_early_alert=dev['early_alert'],
            hit=fail_hit,alert=alerts,early=sum(r['early_hit'] for r in trial),
            early_alert=sum(r['early_alert'] for r in trial),recall=round(fail_hit/fail,5),
            rate=round(alerts/success,5),max_rate=max(r['rate'] for r in trial),
            min_recall=min(r['recall'] for r in trial),
            precision=round(fail_hit/max(fail_hit+alerts,1),5),features=dev['features']))
    return sorted(ranks,key=lambda r:(r['max_rate']>=.2,-r['dev_hit'],-r['hit'],r['alert']))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--place',action='store_true')
    parser.add_argument('--groups',nargs='*',default=[])
    parser.add_argument('--tag',default='initial')
    args=parser.parse_args()
    rows=compare(args.groups,args.place,args.tag)
    board=[r for expert in ['asena','streamvln'] for r in rank(rows,expert)]
    if board:
        save_csv(HERE/(args.tag+'_rank.csv'),board)
