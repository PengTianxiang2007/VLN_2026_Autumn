"""Risk rules; strictly forward state updates, evaluated before any following action."""
from statistics import mean
from evidence import components, facts
from repetition import repetition

import math

def logadd(xs):
    m=max(xs)
    return m+math.log(sum(math.exp(x-m) for x in xs))

def stage_scores(e):
    a,b,c,d=e['lp']
    return {'error':logadd([c,d])-logadd([a,b]),'distance':logadd([a,c,d])-b}

def flow(history,c,extra):
    repeat=set(repetition(extra.get('repeat',[]),2,3,2.55))
    destination={r['t']:r['destination'] for r in extra.get('ledger',[]) if 'destination' in r}
    stages={r['t']:stage_scores(r) for r in extra.get('stage',[])}
    for x in facts(history,c['actions'],extra):
        x['stalled']=x['t'] in repeat
        x['flags']=components(x)
        if x['stop'] and x['t'] in destination:x['destination']=destination[x['t']]
        if x['t'] in stages:x['stage']=stages[x['t']]
        yield x

def stop_score(x,style):
    # Positive scores favor a STOP warning. The global decision uses a sparse
    # panorama along the executed prefix, without any future observation.
    q=x['arrival']
    if style=='global':return .4*q['global']
    if style=='travel':return .2*(q['near']+q['global']+q['far']+1)
    if style=='pair':return .2*(q['near']+q['global']-3)
    if style=='balanced':return .125*sum(q.values())
    raise ValueError(style)

def route_score(x):
    # Two differently worded checks have different baseline agreement.
    recent=x['trail']
    if not recent:return -9
    def combine(row):
        return (row['track']+(row['cross'] if row['cross'] is not None else -6)+4)/2
    latest=combine(recent[-1])
    if len(recent)==1:return latest
    return .75*latest+.25*combine(recent[-2])

def signals(x,version):
    if version==61:
        return 10 if x['flags']['linked' if x['stop'] else 'dual'] else -10
    if x['stalled']:return 10
    if x['stop']:
        if version in (62,63,65):return stop_score(x,'global')+1.5*(x['base']-1)
        if version in (64,66):return stop_score(x,'travel')+1.5*(x['base']-1)
        if version==67:return stop_score(x,'pair')
        if version==68:return stop_score(x,'balanced')+.4*max(-1,min(2,route_score(x)))
        raise ValueError(version)
    if version==62:return 10 if x['flags']['dual'] else -10
    if version in (63,64):return 10 if x['flags']['segment'] else -10
    risk=route_score(x)
    if version in (65,66):
        return risk+(1 if x['flags']['dual'] else -1)
    if version in (67,68):return risk
    raise ValueError(version)

def decide(history,c,extra,version,cut):
    for x in flow(history,c,extra):
        yield signals(x,version)>=cut
