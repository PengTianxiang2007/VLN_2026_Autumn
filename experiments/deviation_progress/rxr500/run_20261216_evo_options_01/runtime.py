"""Single-expert, forward-only implementation shared by the CLI and phase replay."""
from cohorts import GUARD
from online import Frontier
from ledger import notes, PATH, DESTINATION, ENDPOINT
from probe import approach, spread
from trail import pivot
from place import prompt_pair
from choices import score, requirements
from observations import augment, pending
from policies import flow
from collections import deque


def combined(profiles):
    jobs=set().union(*(requirements(p) for p in profiles))
    if 'trail' in jobs or 'conditional_trail' in jobs:
        jobs.discard('lazy_trail')
    if 'trail' in jobs:
        jobs.discard('conditional_trail')
        jobs.discard('stop_trail')
    return sorted(jobs)


class Monitor:
    """One visit per completed window. No total step count or native results."""
    def __init__(self, instruction, features, ask, thumb=None, classify=None):
        self.text=instruction
        self.features=set(features)
        self.ask=ask
        self.classify=classify
        enabled=self.features & {'global','near','far','local','lazy_trail','trail'}
        if 'conditional_trail' in self.features:
            assert 'trail' not in enabled
            enabled.add('lazy_trail')
        if thumb is not None and 'repeat' in self.features:
            enabled.add('repeat')
        self.front=Frontier(ask,thumb,enabled)
        self.log=[]
        self.recent=deque(maxlen=3)
        self.checks=deque([-10,-10],maxlen=2)
        self.progress=[]

    @property
    def extra(self):
        return self.front.extra

    def advance(self,w,actions,repetition=None):
        t=w['end']
        if repetition is not None:
            assert repetition['t']==t and 'repeat' not in self.front.features
            self.extra['repeat'].append(repetition)
        x=self.front.advance(w,actions)
        a=self.front.actions
        assert t==x['t']==len(a)
        if ('conditional_trail' in self.features and not w['stop'] and
                not x['base'] and not x['stalled'] and x['n_seg'] and
                self.front.lazy.ends and self.front.lazy.ends[-1]==t):
            self.front.lazy.review(a,t,True)
            self.extra['trail']=self.front.lazy.observations()
            x=list(flow(self.front.history,dict(actions=a),self.extra))[-1]
        if ('stop_trail' in self.features and w['stop'] and not x['stalled']
                and x['position'] in ('outside','wrong_place') and x['arrival']['global']>=-1
                and self.front.lazy.ends and t-self.front.lazy.ends[-1]<=18):
            # The previous movement boundary had no STOP proposal. Recreate
            # it from that exact prefix. Do not create a new checkpoint for t.
            previous=self.front.history[-2]['end']
            assert w['start']==previous<t
            before=len(self.front.lazy.requests)
            self.front.lazy.review(a[:previous],previous,True)
            for request in self.front.lazy.requests[before:]:
                request['effective']=t
            self.extra['trail']=self.front.lazy.observations()
            x=list(flow(self.front.history,dict(actions=a),self.extra))[-1]
        self.log.append((t,w['read']['observed']))
        entry={'t':t}
        if not w['stop']:
            if ('progress' in self.features and x['base']==2 and len(self.progress)<3
                    and (not self.progress or a[self.progress[-1]:].count(1)>=12)):
                entry['progress']=self.ask(pivot(a,t),t,'progress',PATH,notes(self.log))
                self.progress.append(t)
            self.recent.append(int(x['base']>0))
            x['votes']=sum(self.recent)
        else:
            if 'destination' in self.features:
                ids=approach(a,t,(2,5,8,13,20,28))
                entry['destination']=self.ask(ids,t,'destination',DESTINATION,notes(self.log))
                x['destination']=entry['destination']
            if 'endpoint' in self.features:
                ids=approach(a,t,(1,4,8,12))
                entry['close']=self.ask(ids,t,'endpoint',ENDPOINT,'Current frame '+str(t))
            if 'place' in self.features:
                case={'instruction':self.text,'actions':a}
                self.extra['place']=prompt_pair(case,self.front.history,self.ask)
            if 'stage_stop' in self.features:
                result=self.classify(t,spread(a,t))
                assert result['t']==t
                self.extra['stage']=[result]
                from policies import stage_scores
                x['stage']=stage_scores(result)
        if len(entry)>1:
            self.extra['ledger'].append(entry)
        return pending(augment(x,w,entry,self.extra.get('place')),self.checks)


def decide(x, profiles):
    decisions={}
    for name,p in profiles.items():
        value=score(x,p)
        threshold=p['threshold' if x['stop'] else 'cutoff']
        # Keep the original v58 level-1 observations as a separate diagnostic
        # channel. Only the strict decision counts as an actionable alarm.
        strict=value>=threshold
        decisions[name]=dict(frame=x['t'],score=value,alarm=strict,
                             review=bool(strict or x['base']>=1),stop=x['stop'])
    return decisions


def evidence_at(x):
    """Small trace of what was available when the decision was taken."""
    summary=dict(frame=x['t'],stop=x['stop'],base=x['base'],initial=x['raw'],
                 segment_conflicts=x['n_seg'],repeated_view=x['stalled'],
                 preceding_checks=list(x['prior_checks']),last_checkpoints=x['trail'][-2:])
    if x['trail']:
        summary['route_score']=x['route_check']
    if x['stop']:
        summary.update(position=x['position'],proposal=x['stop_text'],proximity=x['nearby'],
                       final=x['final'],gap=x['gap'],arrival=x['arrival'])
    else:
        summary.update(forward=x['movement'],recent_raw=x['raw_strength'],
                       dual=x['flags']['dual'],votes=x['votes'],progress=x['counter'])
    return summary
