"""Behavioural ablations on identical histories. Report gains AND regressions."""
from collections import Counter
from pathlib import Path
import sys
from summarize import load,HERE,write,summary

COMPARISONS=[
    ('v106','recalibrated','仅调报警条件并去掉历史缩略图'),
    ('recalibrated','M11','增加时空与目标证据，不加问答'),
    ('M11','M9','增加按需问答'),
    ('M9_no_sequence','M9','启用持续冲突和重访'),
    ('M9_even','M9','均匀改为记忆选图与提示'),
    ('M13_no_map','M13','保守规则启用新记忆'),
    ('M13','M19','增加地标匹配、参照关系与问答'),
    ('M19_even','M19','均匀改为地标选图与提示'),
    ('M12','M12-lite','M12 去掉 SigLIP，使用灰度和几何核验'),
    ('M13','M13-lite','M13 去掉 SigLIP，使用灰度和几何核验'),
    ('M14','M14-lite','M14 去掉 SigLIP，使用灰度和几何核验'),
    ('M13_no_link','M13-lite','M13 开启跨到访地点关联'),
]


def differential(group,expert,before,after,meaning,panels):
    ref=panels[before]
    rows=[r for r in panels[after].values() if expert=='both' or r['expert']==expert]
    result=summary(group,after,expert,rows,ref)
    changes=Counter()
    reasons=Counter()
    for x in rows:
        b=ref[x['key']]
        s=x['success']
        changes['requests']+=x['requests']-b['requests']
        if x['alarm']!=b['alarm']:
            reasons[s,x['alarm'],x['reason'] if x['alarm'] else b['reason']]+=1
        if x['early']!=b['early']:
            changes[s,x['early']]+=1
        if x['alarm'] and b['alarm']:
            f0,f1=int(b['first']),int(x['first'])
            if f0!=f1:changes[s,'earlier' if f1<f0 else 'later']+=1
    keys=('trajectories','failures','sr_n','newly_hit','no_longer_hit','newly_alerted','no_longer_alerted',
          'hit_pp','hit_lo','hit_hi','alert_pp','alert_lo','alert_hi','early_hit_pp','early_hit_lo','early_hit_hi')
    status=dict(group=group,expert=expert,before=before,after=after,contrast=meaning,
                **{k:result[k] for k in keys},
                net_hits=result['newly_hit']-result['no_longer_hit'],
                net_alerts=result['newly_alerted']-result['no_longer_alerted'],
                net_early_hits=changes[0,1]-changes[0,0],net_early_alerts=changes[1,1]-changes[1,0],
                hit_both_earlier=changes[0,'earlier'],hit_both_later=changes[0,'later'],
                net_requests=changes['requests'])
    causes=[dict(group=group,expert=expert,before=before,after=after,success=s,alarm_now=v,
                 first_reason=r,n=n) for (s,v,r),n in sorted(reasons.items())]
    return status,causes


def generate(groups,root):
    digest,events=[],[]
    for group in groups:
        panels=load(group)
        for a,b,meaning in COMPARISONS:
            if a not in panels or b not in panels:
                continue
            for expert in ('both','asena','streamvln'):
                entry,causes=differential(group,expert,a,b,meaning,panels)
                digest.append(entry)
                events.extend(causes)
                if expert=='both':
                    print(group,a,'->',b,*(entry[k] for k in
                          ('net_hits','net_alerts','net_early_hits','net_early_alerts','net_requests')))
    write(root/'components.csv',digest)
    if events:write(root/'changed_reasons.csv',events)


if __name__=='__main__':
    if sys.argv[1:]==['--development']:
        generate(['open'],HERE.parents[3]/'outputs/deviation_progress/rxr500'/HERE.name)
    else:generate(['open','D','E','F'],HERE)
