"""Process exactly one completed window. No route lookup or simulator handles."""
import time
import numpy as np
from context_api import sources,Opportunity,query
from adapter import Monitor,SpatialMonitor,requirements
from core.evo_recovery.navigation_bank import NavigationBank
from cues import BASE,shadow
from detector import annotate
from policies import stage_scores
from panel import ALL
from decisions import apply,needs


def local_delta(actions,start,t,thumbnail):
    # Preserve v106's *local* before/after stall detector and drop its
    # last-50 image search. No previous step is consulted before it exists.
    last=next((j for j in range(t-1,start-1,-1) if actions[j]==1),None)
    if last is None:return None
    delta=float(np.abs(thumbnail(last+1)-thumbnail(last)).mean())
    return dict(t=t,view=last+1,delta=round(delta,3),revisit=255,anchor=None)


class ObservedMonitor(Monitor):
    def advance(self,*args,**kwargs):
        self.latest=super().advance(*args,**kwargs)
        return self.latest


class Prefix:
    """Episode state shared by the batch scorer and the single recording CLI."""
    def __init__(self,text,expert,budget,ask,classify):
        self.expert=expert
        policy=BASE[expert]
        self.adapter=SpatialMonitor(text,policy,ask,classify,budget=budget)
        self.adapter.base=ObservedMonitor(text,requirements(policy),ask,classify=classify)
        self.bank=self.adapter.memory=NavigationBank(text,budget)
        self.schedule=Opportunity()
        self.rows=[]

    @property
    def actions(self):
        return self.adapter.base.front.actions

    def advance(self,w,executed,image,delta):
        if delta is not None:delta=dict(delta,revisit=255,anchor=None)
        r=self.adapter.advance(w,list(executed),image,delta)
        r.update(shadow(self.adapter.base.latest,self.expert))
        annotate(r,self.rows,self.actions)
        info=self.bank.retrieve(r,self.actions)
        r.update(info=info,eligible=self.schedule.due(r,info,self.actions),extra=None,probe_s=0)
        self.rows.append(r)
        return r


def question(bank,r,actions,arm):
    memory=dict(visits=bank.visits,instruction=bank.instruction)
    return query(memory,r['info'],actions,arm)


def answer_signals(reply):
    s=stage_scores(reply)
    a,b,c,d=reply['lp']
    return dict(distance=s['distance'],error=s['error'],ahead=a-b,
                beyond=d-max(a,b,c),wrong=c-max(a,b,d))


class Online:
    """Frozen reader. A stop proposal is observable but never executed here."""
    def __init__(self,text,expert,budget,version,ask,classify,check_place):
        self.prefix=Prefix(text,expert,budget,ask,classify)
        self.bank=self.prefix.bank
        self.check_place=check_place
        self.rule=ALL[version]

    def advance(self,w,executed,image,thumbnail):
        tic=time.monotonic()
        s,t=w['start'],w['end']
        rep=local_delta(self.prefix.actions+list(executed),s,t,thumbnail)
        r=self.prefix.advance(w,executed,image,rep)
        ids=r['info']['frames']
        if needs(r,self.prefix.expert,self.rule):
            req=question(self.bank,r,self.prefix.actions,self.rule.arm)
            out=self.check_place(req)
            assert out['digest']==req['digest'] and out['ids']==req['ids']
            ids=out['ids']
            r.update(extra=answer_signals(out),attempts=out['attempts'],probe_s=out['seconds'])
        result=apply(r,self.prefix.expert,self.rule)
        self.bank.record_decision(r,result,ids,elapsed=time.monotonic()-tic)
        return dict(frame=t,stop=r['stop'],**result)
