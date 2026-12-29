from common import *
from policy import level,decisions
from statistics import mean
from collections import Counter
def table(path,data):
    with path.open('w',newline='') as f:
        out=csv.DictWriter(f,list(data[0]))
        out.writeheader()
        out.writerows(data)
def detail(k,data,label,dist,version):
    s=int(label['success'])
    expert='streamvln' if k.startswith('R') else k.split('-')[0]
    r=dict(key=k,expert=expert,scene=label.get('scene',label.get('scene_id')),episode=label['episode_id'],
           version=version,success=s,spl=float(label['spl']),over=int(max(dist)>2))
    for mode,th in [('strict',2),('broad',1)]:
        alerts=[w for w,x in zip(data['windows'],decisions(data['windows'],version)) if x>=th]
        r[mode]=alerts[0]['end'] if alerts else ''
        r[mode+'_early']=int(bool(alerts and not alerts[0]['stop']))
        r[mode+'_during']=int(any(not w['stop'] and dist[w['end']]>2 for w in alerts))
    return r
def summary(data,mode):
    fail=[r for r in data if not r['success']]
    good=[r for r in data if r['success']]
    a,b=[sum(r[mode]!='' for r in g) for g in (fail,good)]
    c,d=[sum(r[mode+'_early'] for r in g) for g in (fail,good)]
    return dict(n=len(data),fail=len(fail),hit=a,early_hit=c,success=len(good),alarm=b,early_alarm=d,
                gap=round(a/len(fail)-b/len(good),5),early_gap=round(c/len(fail)-d/len(good),5),
                over=sum(r['over'] for r in data),during=sum(r[mode+'_during'] for r in data),
                sr=round(mean(r['success'] for r in data),5),spl=round(mean(r['spl'] for r in data),5))
def evaluate(test=False):
    if test:
        keys=[e['case'] for e in read(D/'reserved.json')['rxr']]
        assert len(keys)==150 and all((OUT/'test'/(k+'.json')).exists() for k in keys)
        labels={r['case']:r for r in rows(TEST)}
        distances=read(RXR/'distances.json')
        versions=[38,read(D/'frozen.json')['version']]
        group='test'
    else:
        keys=[c['key'] for c,p in dev()]
        labels={r['backbone']+'-'+r['episode_id']:r for r in rows(D.parent/REF/'paired.csv') if r['seed']=='100'}
        distances={k:v['distances'] for k,v in read(PREV.parent/REF/'distances.json').items()}
        versions=range(38,51)
        group='dev'
    cases=[]
    metrics=[]
    for k in keys:
        data=read(OUT/group/(k+'.json'))
        assert data['key']==k
        for v in versions:cases.append(detail(k,data,labels[k],distances[k],v))
    for v in versions:
        selected=[r for r in cases if r['version']==v]
        for name in ['all']+([] if test else ['asena','streamvln']):
            for mode in ['strict','broad']:
                ss=summary([r for r in selected if name=='all' or r['expert']==name],mode)
                metrics.append(dict(version=v,expert=name,mode=mode,**ss))
                if name=='all':print(v,mode,*ss.values())
        if not test:
            for scene in sorted({r['scene'] for r in selected}):
                for mode in ['strict','broad']:
                    metrics.append(dict(version=v,expert='without '+scene,mode=mode,
                        **summary([r for r in selected if r['scene']!=scene],mode)))
    table(D/(group+'_cases.csv'),cases)
    table(D/(group+'_metrics.csv'),metrics)
if __name__=='__main__':evaluate('test' in sys.argv)
