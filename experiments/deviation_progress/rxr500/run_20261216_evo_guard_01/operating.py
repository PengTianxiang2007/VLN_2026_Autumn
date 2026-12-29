"""Shortlist whole-trajectory operating points. No case-specific rules or training."""
from collections import defaultdict
from math import sqrt
from meter import summary,describe,loaded,save_csv
from plan import HERE
from policies import flow,signals,route_score,stop_score
from statistics import mean
import sys

def bounds(n,k,z=1.96):
    if not n:return (None,None)
    c=(k+z*z/2)/(n+z*z)
    e=z*sqrt(k*(n-k)/n+z*z/4)/(n+z*z)
    return (round(c-e,5),round(c+e,5))

def points():
    # A guard threshold ranges over pre-defined half-unit steps. Early and
    # STOP checks are distinct decisions; never backdate a delayed alert.
    yield (61,1,1)
    for v in (62,63,64):
        for terminal in (1,1.5,2,2.5,3):yield (v,1,terminal)
    for v in (65,66):
        for early in (1,1.5,2):
            for terminal in (1,1.5,2,2.5,3):yield (v,early,terminal)
    for v in (67,68):
        for threshold in (1,1.5,2):yield (v,threshold,threshold)
    for v in (71,72,73):
        for terminal in (1,1.5,2):yield (v,1,terminal)
    for v in (69,70):
        for early in (1,1.5,2):
            for terminal in (1,1.5,2,2.5,3):yield (v,early,terminal)

def version_has_tiebreak(v):return v in (71,72,73)

def risk(x,v):
    if v<=68:return signals(x,v)
    if v==74:
        # Conservative subset: require the corroborated segment as well.
        return min(signals(x,63),risk(x,72))
    if v in (75,76):
        parent=72 if v==75 else 62
        score=risk(x,parent)
        if x['stop'] and not x['stalled']:score+=.25*x['destination']
        return score
    if v in (77,78,79):
        parent=62 if v==79 else 72
        score=risk(x,parent)
        if x['stalled']:return score
        if x['stop']:return score+x['stage']['distance']
        if v!=77 and 'stage' in x and x['stage']['error']>=.5:return 10
        return score
    if v in (80,81):
        score=signals(x,65)
        if not x['stop'] or x['stalled']:return score
        return score+(x['stage']['distance'] if v==80 else .25*x['destination'])
    if v==82:
        # Keep the original STOP scale. In motion only score checkpoints
        # where the primary detector could already issue a warning.
        if x['stop'] or risk(x,72)<0:return risk(x,72)
        return signals(x,65)
    if version_has_tiebreak(v):
        if x['stalled']:return 10
        if not x['stop']:
            if v==71:return signals(x,62)
            z=route_score(x)
            return 10 if ((x['flags']['dual'] and z>=-1) or (x['base'] and z>=2.5)) else -10
        global_margin=x['arrival']['global']
        if v==72 or abs(global_margin)>=2:return signals(x,62)
        # Disagreement about a borderline STOP is resolved with approach images.
        paired=(global_margin+x['arrival']['near']+x['arrival']['far'])/3
        return .4*paired+1.5*(x['base']-1)
    if not x['stop']:return signals(x,65)
    if x['stalled']:return 10
    if x['flags']['linked']:return 10
    return signals(x,v-4)

def evaluate_rows(rows,settings):
    results=[]
    for version,early,terminal in settings:
        details=[]
        for info,h,features in rows:
            flags=[risk(x,version)>=(terminal if x['stop'] else early) for x in features]
            details.append(describe(info,h,flags))
        results.append((dict(version=version,early=early,terminal=terminal),details))
    return results

def evidence(group,fields):
    return [(i,h,list(flow(h,c,e))) for i,h,c,e in loaded(group,fields)]

def report(groups,results,output):
    by_batch=[]
    for setting,details in results:
        all_s=summary(details)
        result=dict(setting,**all_s)
        good_high=bounds(all_s['success'],all_s['alert'],1.645)[1]
        result.update(upper_success_alarm=good_high)
        for g in groups:
            m=summary([r for r in details if r['group']==g])
            result.update({g+'_'+k:v for k,v in m.items() if k in ('rate','recall','hit','alert','early_hit','early_alert')})
        result['max_rate']=max(result[g+'_rate'] for g in groups)
        result['min_recall']=min(result[g+'_recall'] for g in groups)
        by_batch.append(result)
    save_csv(HERE/output,by_batch)
    for threshold in (.15,.2,.25):
        print('Limit',threshold)
        eligible=[r for r in by_batch if r['max_rate']<threshold]
        for r in sorted(eligible,key=lambda x:(-x['hit'],-x['early_hit'],x['alert']))[:5]:
            print(*[r[k] for k in ('version','early','terminal','hit','alert','early_hit','early_alert','max_rate','min_recall','upper_success_alarm')])
if __name__=='__main__':
    mode=sys.argv[1]
    settings=list(points())
    fields=['end','repeat','trail']
    if mode=='end':
        settings=[s for s in settings if s[0]<=64]
        fields.remove('trail')
    groups=['dev'] if mode=='dev' else ['a','b']
    rows=[r for g in groups for r in evidence(g,fields)]
    if groups!=['dev']:
        from inputs import sp
        allowed={(int(r['version']),float(r['early']),float(r['terminal'])) for r in sp.rows(HERE/'screen_dev.csv')
                 if int(r['hit'])>=42 and int(r['alert'])<25}
        settings=[s for s in settings if s in allowed]
    report(groups,evaluate_rows(rows,settings),'screen_'+mode+'.csv')
