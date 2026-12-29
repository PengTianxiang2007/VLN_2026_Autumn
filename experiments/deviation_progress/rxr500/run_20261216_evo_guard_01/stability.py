"""Outcome-stratified, paired reporting. Use scene omissions as sensitivity checks."""
from meter import summary,describe,save_csv,loaded
from operating import bounds,risk
from plan import HERE,OUT,read,sha
from policies import flow
from inputs import alarms
from collections import defaultdict
import sys

def result(info,h,seq,s):
    v=s['version']
    if v==58:
        flags=[k>=2 for k in alarms(h,58)]
    else:
        flags=[risk(x,v)>=s['terminal' if x['stop'] else 'early'] for x in seq]
    row=describe(info,h,flags)
    return dict(name=s['name'],version=v,**row)

def totals(rows):
    r=summary(rows)
    f,n=r['hit'],r['fail']
    fp,m=r['alert'],r['success']
    return dict(**r,early_recall=round(r['early_hit']/n,5),early_rate=round(r['early_alert']/m,5),
        balanced_accuracy=round((f/n+1-fp/m)/2,5),f1=round(2*f/(f+n+fp),5),
        failure_low=bounds(n,f)[0],failure_high=bounds(n,f)[1],
        success_low=bounds(m,fp)[0],success_high=bounds(m,fp)[1],
        max_allowed=(m-1)//5,meets_limit=5*fp<m)

def paired(old,new):
    p={r['key']:r for r in old}
    assert len(new)==len(old) and {r['key'] for r in new}==set(p)
    d={}
    for outcome,name in enumerate(['fail','success']):
        sub=[r for r in new if r['success']==outcome]
        for metric in ['alarm','early']:
            for prev,now in [(1,0),(0,1)]:
                d[f'{name}_{metric}_{prev}{now}']=sum(p[r['key']][metric]==prev and r[metric]==now for r in sub)
    return d

def report(rows,settings,prefix):
    stats=[];changes=[];omissions=[]
    groups=sorted({r['group'] for r in rows})
    if len(groups)>1:groups.append('pooled')
    for g in groups:
        subset=[r for r in rows if g=='pooled' or r['group']==g]
        old=[r for r in subset if r['version']==58]
        for s in settings:
            name=s['name']
            sub=[r for r in subset if r['name']==name]
            info=dict(group=g,name=name)
            r=totals(sub)
            stats.append(dict(**info,**r))
            print(g,name,'failure',r['hit'],r['fail'],'success',r['alert'],r['success'],'early',r['early_hit'],r['early_alert'],'SR/SPL',r['sr'],r['spl'])
            if s['version']!=58:changes.append(dict(**info,**paired(old,sub)))
            for sc in sorted({r['scene'] for r in sub}):
                omissions.append(dict(**info,omitted=sc,**totals([r for r in sub if r['scene']!=sc])))
    for name,items in [('cases',rows),('metrics',stats),('pairs',changes),('by_omission',omissions)]:
        if items:save_csv(HERE/(prefix+'_'+name+'.csv'),items)
if __name__=='__main__':
    options=[dict(name='v58',version=58,early=2,terminal=2),
             dict(name='v61',version=61,early=1,terminal=1),
             dict(name='v62',version=62,early=1,terminal=1.5),
             dict(name='v64',version=64,early=1,terminal=2.5)]
    records=[result(i,h,seq,s) for g in ('a','b') for i,h,c,e in loaded(g,['end','repeat'])
             for seq in [list(flow(h,c,e))] for s in options]
    report(records,options,'interim')
