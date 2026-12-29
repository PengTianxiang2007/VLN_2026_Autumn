"""Assess a new question on development only before committing validation resources."""
import sys
from statistics import mean,median
from meter import loaded,summary,describe
from policies import flow,signals,stage_scores

def features(steps,extra,kind):
    recent=[]
    for x in steps:
        readings=[s for s in extra[kind] if s['t']==x['t']]
        if readings:
            score=readings[0]
            if kind=='ledger':
                if x['stop']:
                    x['destination']=score['destination']
                    x['close']=score['close']
                else:recent.append(score['progress'])
            else:
                pair=stage_scores(score)
                if x['stop']:x['distance']=pair['distance']
                else:recent.append(pair['error'])
        x['alternative']=recent[-1] if recent else -10
        yield x

def show(label,records):
    a,b=[[s for l,s in records if k==l] for k in (0,1)]
    if not a or not b:return
    auc=mean(1 if x>y else .5 if x==y else 0 for x in a for y in b)
    print(label,'failures',len(a),'successes',len(b),'medians',median(a),median(b),'auc',round(auc,4))
    print([(round(z,3),sum(x>z for x in a),sum(x>z for x in b)) for z in [sorted(b,reverse=True)[int(len(b)*f)] for f in (.05,.10,.15,.19)]])

def assess(kind):
    data=loaded('dev',['trail','end','repeat',kind])
    steps=[(i,h,list(features(flow(h,c,e),e,kind))) for i,h,c,e in data]
    for field in (['destination','close'] if kind=='ledger' else ['distance']):
        show(field,[(i['success'],s[-1][field]) for i,h,s in steps if s[-1]['stop']])
    show('moving',[(i['success'],max([-10]+[x['alternative'] for x in s if not x['stop']])) for i,h,s in steps])
    for z in [-2,-1,0,1,2,3,4]:
        for v in [62,65]:
            def alarm(x):
                if x['stalled']:return True
                if x['stop']:
                    alt=x.get('destination',x.get('distance'))
                    return signals(x,v)+.25*(alt-z)>=1.5
                return signals(x,v)>=1
            report=summary([describe(i,h,[alarm(x) for x in s]) for i,h,s in steps])
            print(z,v,report['hit'],report['alert'])
if __name__=='__main__':assess(sys.argv[1])
