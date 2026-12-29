"""Summarize STOP evidence on development captures with a proposed STOP."""
from meter import *
from statistics import mean,median

def show(data):
    for metric in ('near','far','global','local','all','travel','global+local','terminal','combined'):
        groups=[[],[]]
        for i,h,c,e in data:
            x=e['end']
            if not x:continue
            assert h[-1]['stop']
            vote=list(alarms(h,58))[-1]-1
            value={**x,'all':mean(x.values()),'travel':mean([x[t] for t in ('near','far','global')]),
                   'global+local':mean([x['global'],x['local']]),'terminal':vote,
                   'combined':mean(x.values())+vote}[metric]
            groups[i['success']].append(value)
        a,b=groups
        auc=mean([1 if x>y else .5 if x==y else 0 for x in a for y in b])
        print(metric,len(a),len(b),round(mean(a),2),round(mean(b),2),'auc',round(auc,3),
              [(round(z,3),sum(x>z for x in a),sum(x>z for x in b)) for z in [sorted(b,reverse=True)[int(len(b)*f)] for f in (.05,.10,.15,.19)]])
if __name__=='__main__':show(loaded('dev',['end']))
