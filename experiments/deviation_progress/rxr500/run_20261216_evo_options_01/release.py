"""Make an immutable menu from development plus validation, excluding C and D outcomes."""
import sys
from collections import defaultdict
from cohorts import HERE, OUT, GUARD, SAMPLE, ROOT, now, read, sha, once
from data_options import examples_for
from meter import describe, save_csv
from stability import totals
from choices import BASELINES, candidates, alarm
from runtime import combined
from evaluate_profiles import predict


def sources():
    guard=read(GUARD/'locked.json')
    inherited=guard['sources']
    for name,digest in inherited.items():
        assert sha(ROOT/name)==digest,name
    files=[*HERE.glob('*.py'),SAMPLE,HERE/'selection.json',GUARD/'locked.json',
           HERE/'validation_sealed.json',HERE/'screened_metrics.csv',HERE/'overlap_flags.json',
           HERE/'nominations.csv',HERE/'transfer_rank.csv',HERE/'transfer.csv']
    return dict(inherited,**{str(f.relative_to(ROOT)):sha(f) for f in files})


def configurations():
    lookup=dict(candidates())
    policies={v:{e:BASELINES[v] for e in ('asena','streamvln')} for v in ('v58','v72','v82')}
    chosen=read(HERE/'selection.json')
    for option in chosen['choices']:
        assert option['id'] not in policies
        profiles={e:lookup[option[e]] for e in ('asena','streamvln')}
        assert profiles not in policies.values()
        policies[option['id']]=profiles
    return chosen,policies


def evaluate(groups,policies):
    records=[]
    watch_cases=[]
    watch=[]
    out=[]
    by_scene=[]
    for group in groups:
        data=examples_for(group)
        for i,h,steps in data:
            for name,profiles in policies.items():
                p=profiles[i['expert']]
                r=describe(i,h,[alarm(x,p) for x in steps])
                records.append(dict(version=name,**r))
                flags=[x['base']>=1 or alarm(x,p) for x in steps]
                watch_cases.append(dict(version=name,**describe(i,h,flags)))
        for name in policies:
            all_rows=[r for r in records if r['version']==name and r['group']==group]
            experts=sorted({r['expert'] for r in all_rows})
            if len(experts)>1:
                experts.append('combined')
            for expert in experts:
                part=[r for r in all_rows if expert=='combined' or r['expert']==expert]
                result=dict(version=name,group=group,expert=expert,**totals(part))
                out.append(result)
                wide=[r for r in watch_cases if r['version']==name and r['group']==group and
                      (expert=='combined' or r['expert']==expert)]
                watch.append(dict(version=name,group=group,expert=expert,**totals(wide)))
                for sc in sorted({r['scene'] for r in part}):
                    remain=totals([r for r in part if r['scene']!=sc])
                    by_scene.append(dict(version=name,group=group,expert=expert,omit=sc,**remain))
    save_csv(HERE/'screened_metrics.csv',out)
    save_csv(HERE/'screened_wide_metrics.csv',watch)
    save_csv(HERE/'screened_cases.csv',records)
    save_csv(HERE/'screened_omissions.csv',by_scene)
    return out


def verify_validation(policies):
    profiles={k:p['asena'] for k,p in policies.items()}
    checks=defaultdict(list)
    for k in read(HERE/'validation_sealed.json')['front']:
        bundle=read(OUT/'readings'/(k+'.json'))
        result=predict(read(OUT/'rgb'/(k+'.json')),bundle,profiles)
        for version,entry in result['decisions'].items():
            checks[version].append(entry)
    save_csv(HERE/'validation_asena_cost.csv',[
        dict(version=v,n=len(records),**{f:round(sum(i[f] for i in records)/len(records),3)
            for f in ('requests','until_first','extra')}) for v,records in checks.items()])


def main(lock):
    chosen,policies=configurations()
    assert not (HERE/'frozen.json').exists(), 'Already frozen'
    assert not list((OUT/'json_pass').glob('[AS]*.json*'))
    summary=evaluate(['dev','a','b','validation'],policies)
    for version in policies:
        rows=[r for r in summary if r['version']==version]
        print(version,' '.join('%s/%s %d/%d'%(r['group'],r['expert'][:3],r['hit'],r['alert']) for r in rows))
        if lock and version not in BASELINES:
            assert all(r['meets_limit'] for r in rows),version
            asena=next(r for r in rows if r['expert']=='asena' and r['group']=='dev')
            assert asena['hit']>14,version
    if lock:
        verify_validation(policies)
        features=combined([p for by_expert in policies.values() for p in by_expert.values()])
        if 'place' in features:
            raise ValueError('The exploratory place queries are not part of the validated menu')
        frozen=dict(locked_at=now(),scope=chosen['scope'],policies=policies,features=features,
                    pre_test_primary=chosen['pre_test_primary'],
                    sources=sources(),plan=sha(SAMPLE),guard=sha(GUARD/'locked.json'),
                    model='Qwen3.8-27B-FP8',navigation_seed=100,supervisor_seed=2,temperature=0)
        once(HERE/'frozen.json',frozen)
        print(now(),'locked',sha(HERE/'frozen.json'),features)


if __name__=='__main__':
    main(sys.argv[1:]==['lock'])
