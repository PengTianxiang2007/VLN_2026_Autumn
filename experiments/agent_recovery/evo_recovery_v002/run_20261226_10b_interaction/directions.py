"""Secondary contrasts after the preregistered 10b interaction. Never used to choose cases."""
import math
from collections import Counter
from statistics import mean
from report import HERE,collect,ARMS,CONDITIONS,compare,describe,dump,table


def main():
    rows=collect()
    assert len(rows)==60
    main_group=[r for r in rows if r['moving']]
    assert len(main_group)==41
    summary={}
    for st in CONDITIONS:
        for a in ARMS:
            k=st+'_'+a
            for r in rows:
                plan=r[k+'_first']
                assert plan
                r[k+'_F']=int(plan[0]=='F')
    for g,rs in [('moving',main_group),('near',[q for q in rows if not q['moving']])]:
        summary[g]=dict(n=len(rs),native=describe(rs,'native'),mean_turn=mean(q['turn_steps'] for q in rs),
          worst_drift=max(q['turn_drift_m'] for q in rs),mean_translation_actions=mean(q['h']-q['t'] for q in rs))
        for a in ARMS:
            stats={st:describe(rs,st+'_'+a) for st in CONDITIONS}
            for i,j in [('off','heading'),('heading','restored'),('off','restored')]:
                stats[j+'_vs_'+i]=compare(rs,i+'_'+a,j+'_'+a,ci=True)
            summary[g][a]=stats
        for st in CONDITIONS:
            summary[g][st]=dict(counts={a:dict(Counter(q[st+'_'+a+'_first'][0] for q in rs)) for a in ARMS},
              contrast={a:mean(q[st+'_'+a+'_F']-q[st+'_original_F'] for q in rs) for a in ARMS[1:]})
    dump(HERE/'directions.json',summary)
    print('worst drift',max(q['turn_drift_m'] for q in rows))
    v=summary['moving']
    print('mean steps',v['mean_turn'],v['mean_translation_actions'])
    for st in CONDITIONS:print(st,v[st]['counts'])
    for a in ARMS:
        for k in ('heading_vs_off','restored_vs_heading'):
            b=v[a][k]
            print(a,k,b['win'],b['loss'],b['p_episode'],b['p_scene'],b['scene_bootstrap95'])


if __name__=='__main__':main()
