"""Hold a weak M13 movement alarm for exactly one further scheduled review."""
import time
from copy import deepcopy
from bridge import ROOT
from supported import apply as current,PANEL
from policy_runtime import Prefix,local_delta


class Confirmation:
    def __init__(self,expert):
        self.expert=expert
        self.pending=None
        self.trace=[]

    def advance(self,r):
        before=self.pending
        self.pending=None
        base=current(r,self.expert,PANEL['M13'])
        alarm=base['alarm']
        reason=base['reason']
        outcome='none'
        if before and r['t']<=before['at']:raise ValueError('stale evidence')
        if r['stop'] or r['stalled']:
            if before:outcome='stop_review' if r['stop'] else 'stall_review'
        elif alarm and ((r['consecutive'] and r['alarm']) or (r['dual'] and r['route']>=1.5)):
            if before:outcome='independent_alarm'
        else:
            same=bool(before and r['anchor']==before['anchor'] and r['active']==before['clause'])
            moved=bool(same and r['place']!=before['place'] and r['advanced']>=2)
            fresh=bool(moved and r['b'] and (alarm or (r['state']=='disputed' and
                             r['segment'] and r['seg']>before['conflicts'])))
            if fresh:
                alarm=True
                reason='confirmed_next_window'
                outcome='confirmed'
            else:
                if before:
                    outcome='progress_revised' if not same else 'no_new_support'
                if alarm:
                    self.pending=dict(at=r['t'],clause=r['active'],anchor=r['anchor'],place=r['place'],
                                      conflicts=r['seg'],views=r['info']['frames'][:],reason=reason)
                    reason='pending_motion'
                    alarm=False
        if before or self.pending:
            self.trace.append(dict(t=r['t'],previous=before,resolution=outcome,pending=self.pending))
        return dict(alarm=bool(alarm),wide=bool(base['wide'] or alarm),queried=False,reason=reason)


class DelayedOnline:
    def __init__(self,text,expert,budget,ask,classify):
        self.prefix=Prefix(text,expert,budget,ask,classify)
        self.bank=self.prefix.bank
        self.reader=Confirmation(expert)

    def advance(self,w,executed,image,thumbnail):
        tic=time.monotonic()
        t=w['end']
        delta=local_delta(self.prefix.actions+list(executed),w['start'],t,thumbnail)
        r=self.prefix.advance(w,executed,image,delta)
        n=len(self.reader.trace)
        d=self.reader.advance(r)
        if len(self.reader.trace)>n:r['confirmation']=deepcopy(self.reader.trace[-1])
        self.bank.record_decision(r,d,r['info']['frames'],elapsed=time.monotonic()-tic)
        return dict(frame=t,stop=r['stop'],**d)

    def handoff_context(self):
        return dict(self.bank.handoff_context(),recent_confirmations=deepcopy(self.reader.trace[-3:]))

    def snapshot(self):
        return dict(self.bank.snapshot(),confirmations=deepcopy(self.reader.trace))
