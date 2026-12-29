"""Causal monitor. No score file, trajectory length, pose, or reference input."""
from inputs import alarms
from policies import flow
from probe import STOP,FAR,WHOLE,LOCAL,spread,approach
from trail import TRACK,BREAK,pivot
from ledger import notes,PATH,DESTINATION,ENDPOINT
from lazy import LazyTrail
from stage import due

class Frontier:
    def __init__(self,ask,thumb,features,ask_stage=None):
        self.ask=ask
        self.thumb=thumb
        self.features=features
        self.ask_stage=ask_stage
        if 'stage' in features or 'stage_stop' in features:assert ask_stage is not None
        self.actions=[]
        self.history=[]
        self.extra=dict(trail=[],repeat=[],ledger=[],end={})
        if 'lazy_trail' in features:
            assert 'trail' not in features
            self.lazy=LazyTrail(ask)
            self.extra['trail_requests']=self.lazy.requests
        self.visits=[]
        self.forward=0
        self.checked=-1
        self.records=[]

    def visit(self,s,t):
        import numpy as np
        moves=[j for j in range(s,t) if self.actions[j]==1]
        if not moves:return
        j=moves[-1]
        self.forward+=len(moves)
        view=self.thumb(j+1)
        delta=float(np.abs(view-self.thumb(j)).mean())
        cand=[(float(np.abs(view-x).mean()),k) for n,k,x in self.visits if self.forward-n>=10]
        diff,anchor=min(cand,default=(255,None))
        self.visits=(self.visits+[(self.forward,j+1,view)])[-50:]
        self.extra['repeat'].append(dict(t=t,view=j+1,delta=round(delta,3),revisit=round(diff,3),anchor=anchor))

    def advance(self,w,executed):
        s,t=w['start'],w['end']
        assert len(self.actions)==s and t==s+len(executed) and 0 not in executed
        self.actions.extend(executed)
        self.history.append(w)
        a=self.actions
        if 'repeat' in self.features:self.visit(s,t)
        if 'stage' in self.features or ('stage_stop' in self.features and w['stop']):
            stages=self.extra.setdefault('stage',[])
            if due(a,t,w['stop'],stages):
                stages.append(self.ask_stage(t,spread(a,t)))
        if 'lazy_trail' in self.features and not w['stop']:
            current=list(flow(self.history,dict(actions=a),self.extra))[-1]
            self.lazy.review(a,t,current['base']>0 and not current['stalled'])
            self.extra['trail']=self.lazy.observations()
        if 'trail' in self.features and not w['stop']:
            previous=self.extra['trail']
            last=previous[-1]['t'] if previous else 0
            if a[last:].count(1)>=8 or t-last>=18:
                context='Current frame '+str(t)+'. No stop has been proposed.'
                score=self.ask(spread(a,t),t,'track',TRACK,context)
                cross=None
                if score>=-2 or (previous and previous[-1]['track']>=0):
                    cross=-self.ask(pivot(a,t),t,'exit',BREAK,context)
                previous.append(dict(t=t,track=score,cross=cross))
        if w['stop']:
            views={'global':(spread(a,t),WHOLE,1),'near':(approach(a,t,(1,3,6,9,12,16,20)),STOP,1),
                   'far':(approach(a,t,(2,5,9,14)),FAR,-1),'local':([t],LOCAL,1)}
            for job,(ids,prompt,sign) in views.items():
                if job in self.features:
                    self.extra['end'][job]=self.ask(ids,t,job,prompt,'Proposed STOP at frame '+str(t)+'.')*sign
        if 'ledger' in self.features or 'destination' in self.features:
            self.records.append((t,w['read']['observed']))
            prior=self.extra['ledger']
            if w['stop']:
                vote=self.ask(approach(a,t,(2,5,8,13,20,28)),t,'destination',DESTINATION,notes(self.records))
                entry=dict(t=t,destination=vote)
                if 'ledger' in self.features:
                    entry['close']=self.ask(approach(a,t,(1,4,8,12)),t,'endpoint',ENDPOINT,'Current frame '+str(t))
                prior.append(entry)
            elif 'ledger' in self.features and len(prior)<3 and (not prior or a[prior[-1]['t']:].count(1)>=12) and list(alarms(self.history,58))[-1]==2:
                vote=self.ask(pivot(a,t),t,'progress',PATH,notes(self.records))
                prior.append(dict(t=t,progress=vote))
        x=list(flow(self.history,dict(actions=a),self.extra))[-1]
        return x
