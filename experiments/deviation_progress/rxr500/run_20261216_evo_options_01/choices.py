"""Fixed, inspectable rule families. Per-expert calibration is chosen before the paired test."""
from statistics import median
from cohorts import GUARD
from operating import risk


def profile(motion, cutoff, end, threshold):
    return dict(motion=motion, cutoff=cutoff, end=end, threshold=threshold)


BASELINES = {
    'v58': profile('v58',2,'v58',2),
    'v62': profile('v62',1,'global',1.5),
    'v72': profile('v72',1,'global',1.5),
    'v82': profile('v82',1.5,'global',1.5),
}


def motion(x, method):
    if method=='v58':
        return x['base']
    if x['stalled']:
        return 10.
    if method in ('v62','v63','v65','v72','v82'):
        return risk(x,int(method[1:]))
    if method=='persistent':
        # Extra caution when the scene is ambiguous enough to trigger a single warning.
        if x['base'] < 2:
            return -10.
        return (int(x['n_seg']>=2) + int(x['raw_strength']>=2)
                + int(x['continuous']>=2) + int(x['votes']>=2))
    if method=='progress':
        if not x['flags']['segment']:
            return -10.
        if x['raw_strength']>=2:
            return 10.
        return x['n_seg']
    if method=='consecutive':
        if not x['flags']['segment']:
            return -10.
        return x['votes']
    if method=='confirmed':
        if not x['base']:
            return -10.
        weight = 1 if x['flags']['dual'] else -1
        repeated = .5 if x['continuous']>=2 else 0
        return x['route_check'] + weight + repeated
    if method in ('checkpoint','renew'):
        # A missed transition can remain unresolved after the base reader
        # returns to OK. It needs a newly observed prefix to trigger this rule.
        parent, track, score = (('cross', 2, 2) if method=='checkpoint'
                                else ('delayed', 3, 1.5))
        if x['n_seg'] and x['trail']:
            last=x['trail'][-1]
            if last['t']==x['t'] and last['track']>=track and x['route_check']>=score:
                return 10.
        return motion(x,parent)
    if method in ('patrol','joint','proactive'):
        # With no unresolved segment, require an even stronger disagreement
        # on a new checkpoint after forward travel. A turn by itself cannot
        # activate this additional check.
        if x['trail'] and x['movement']>0:
            last=x['trail'][-1]
            if last['t']==x['t'] and last['track']>=3 and x['route_check']>=2:
                return 10.
        if method=='proactive':
            return motion(x,'v62')
        if method=='joint' and x['n_seg'] and x['base'] and x['raw_strength']>=2:
            return 10.
        return motion(x,'checkpoint')
    if method=='delayed':
        # Only use a preceding disputed reading with fresh independent
        # support from the original monitor. The alarm time remains current.
        support=max(x['prior_checks'])+.5 if x['base'] and x['raw'] else -10.
        return max(x['hint'],support)
    if method=='cross':
        if not x['base'] or not x['trail']:
            return -10.
        checkpoint=x['trail'][-1]
        cross=checkpoint['cross']
        if cross is None:
            return -10.
        # One positive decision should not dominate a sharply conflicting second view.
        both=min(checkpoint['track'],cross+4.)
        return (x['route_check']+both)*.5 + (1 if x['flags']['dual'] else -1)
    if method=='notes':
        # A strong route alarm can be contradicted by the control question.
        if not x['base']:
            return -10.
        score=x['route_check']+(1 if x['flags']['dual'] else -1)
        if x['counter'] is not None:
            score+=max(-1,min(1,x['counter']/4))
        return score
    raise ValueError(method)


def terminal(x, method):
    b=x['base']
    if method=='v58':
        return b
    if x['stalled']:
        return 10.
    if method=='direct':
        return b
    q=x['arrival']
    if method=='global':
        return risk(x,72)
    if method in ('staged','ordered_review'):
        # A STOP can be premature despite no movement alarm. Check either
        # the four possible route stages or the ordered landmark evidence.
        other='stage' if method=='staged' else 'ordered'
        return max(terminal(x,'doorway'),terminal(x,other))
    if method in ('approach','doorway','remaining','anchored'):
        # Reconcile an earlier departure with two fresh endpoint readings.
        # A landmark ahead can be close. Require a separate "elsewhere"
        # verdict, or a recent visual route conflict, before escalating.
        outside=x['position'] in ('outside','wrong_place')
        recent=(x['trail'] and x['trail'][-1]['t']>=x['t']-18 and x['route_check']>=1.5)
        still_ahead=x['off'] and x['nearby']=='ahead'
        if outside and q['global']>=-1 and (recent or still_ahead):
            return 10.
        parent={'approach':'supported','doorway':'pending','remaining':'outside','anchored':'ordered'}
        return terminal(x,parent[method])
    if method in ('supported','outside'):
        # No segment conflict: a vague claim of being elsewhere is weak
        # evidence, especially when the destination could be just off-screen.
        segment=x['n_seg']>0
        specific=x['final'] in ('wrong','unfinished') or x['gap'] in ('substantial','incompatible')
        short=x['stop_text']=='short'
        if method=='supported':
            corroborated=segment or short or specific
        else:
            # A known departure and an independently rejected endpoint
            # support escalation even if the original STOP warning was weak.
            outside=x['position'] in ('outside','wrong_place')
            if segment and outside and q['global']>=0 and (b or x['n_seg']>=2):
                return 10.
            corroborated=segment or (specific and (short or q['global']>=1))
        return terminal(x,'pending') if corroborated else -10.
    if method=='pending':
        earlier,latest=x['prior_checks']
        conflict=latest>=1.5 or min(earlier,latest)>=1
        if conflict and b>=1 and q['global']>=-1:
            return 10.
        return terminal(x,'unfinished')
    if method in ('unfinished','short','gap'):
        # A robot that stops short and has an independently identified
        # outstanding requirement is distinct from a disputed room identity.
        broken=x['final'] in ('wrong','unfinished')
        if method=='short':
            evidence=broken and x['stop_text']=='short'
        elif method=='gap':
            evidence=broken and x['gap']=='substantial'
        else:
            evidence=broken and x['nearby']!='unclear'
        if b==2 and evidence and q['global']>=-3:
            return 10.
        return risk(x,72)
    if method=='ordered':
        return risk(x,72) + .25*x['destination']
    if method=='stage':
        return risk(x,72) + x['stage']['distance']
    if method=='near':
        # Require joint evidence from the beginning of the route and the current approach.
        return .4*q['global'] + .7*x['close'] + 1.25*(b-1)
    if method=='panel':
        # Each check has a different question orientation. All contributions are
        # aligned so positive means that further travel is needed.
        corroboration=median([.5*q['global'], x['close'], x['stage']['distance'],
                              .5*(x['destination']-2), .5*(q['near']-3)])
        return corroboration + (b-1)
    if method=='place':
        return (b-1)+median([.5*q['global'],.5*x['match'],.5*x['remaining']])
    if method=='mixed':
        return .25*(q['global']+x['match']+x['remaining']) + 1.25*(b-1)
    raise ValueError(method)


def score(x,p):
    if x['stop']:
        return terminal(x,p['end'])
    return motion(x,p['motion'])


def alarm(x,p):
    return score(x,p)>=p['threshold' if x['stop'] else 'cutoff']


def requirements(p):
    m,e=p['motion'],p['end']
    use=set()
    if m!='v58' or e!='v58':
        use.add('repeat')
    if m in ('v72','v82','confirmed','cross','notes','delayed') or e in ('pending','supported','outside'):
        use.add('lazy_trail')
    if e in ('doorway','approach','remaining','staged','ordered_review','anchored'):
        use.update(('lazy_trail','stop_trail'))
    if m in ('v65','patrol','joint','proactive'):
        use.discard('lazy_trail')
        use.discard('stop_trail')
        use.add('trail')
    if m in ('checkpoint','renew'):
        use.discard('lazy_trail')
        use.add('conditional_trail')
    if m=='notes':
        use.add('progress')
    if e not in ('v58','direct'):
        use.add('global')
    if e in ('ordered','panel','ordered_review','anchored'):
        use.add('destination')
    if e in ('stage','panel','staged'):
        use.add('stage_stop')
    if e in ('near','panel'):
        use.add('endpoint')
    if e=='panel':
        use.add('near')
    if e in ('place','mixed'):
        use.add('place')
    return use


def candidates(place=False):
    for name,p in BASELINES.items():
        yield name,p
    # Calibrate motion separately from the STOP decision. These grids are
    # deliberately coarse. Both experts see the same set of choices.
    for i,(m,levels,e,thresholds) in enumerate([
        ('persistent',(2,3,4),'direct',(2,)),
        ('persistent',(2,3,4),'global',(.5,1.5,2.5)),
        ('v63',(1,),'global',(.5,1.5,2.5)),
        ('v82',(1.5,2),'global',(.5,1,1.5,2)),
        ('v82',(1.5,2),'ordered',(1.5,2,2.5)),
        ('v82',(1.5,2),'stage',(1.5,2,2.5)),
        ('v82',(1.5,2),'near',(1,1.5,2)),
        ('v82',(1.5,2),'panel',(1,1.5,2)),
        ('v65',(1.5,2),'panel',(1,1.5,2)),
        ('confirmed',(1.5,2),'ordered',(1.5,2,2.5)),
        ('cross',(1,1.5,2),'stage',(1.5,2,2.5)),
        ('notes',(1.5,2),'panel',(1,1.5,2)),
        ('v62',(1,),'direct',(2,)),
        ('v82',(1.5,2),'direct',(2,)),
        ('v65',(1.5,2),'ordered',(1.5,2,2.5)),
        ('v82',(1.5,2),'place',(.5,1,1.5)),
        ('confirmed',(1.5,2),'mixed',(1,1.5,2)),
        ('v82',(1.5,2),'short',(1.5,2)),
        ('v82',(1.5,2),'unfinished',(1.5,2)),
        ('v82',(1.5,2),'gap',(1.5,2)),
        ('v65',(1.5,2),'short',(1.5,2)),
        ('progress',(3,4),'short',(1.5,2)),
        ('consecutive',(2,3),'short',(1.5,2)),
        ('v63',(1,),'short',(1.5,2)),
        ('v62',(1,),'short',(1.5,2)),
        ('v62',(1,),'ordered',(1.5,2,2.5)),
        ('v62',(1,),'stage',(1.5,2,2.5)),
        ('cross',(1.5,2),'unfinished',(1.5,2)),
        ('notes',(1.5,2),'short',(1.5,2)),
        ('v65',(1.5,2),'direct',(2,)),
        ('delayed',(2,2.5),'pending',(1.5,2)),
        ('delayed',(2,2.5),'short',(1.5,2)),
        ('v82',(1.5,2),'pending',(1.5,2)),
        ('v65',(1.5,2),'pending',(1.5,2)),
        ('cross',(1.5,2),'pending',(1.5,2)),
        ('checkpoint',(1.5,2),'pending',(1.5,2)),
        ('renew',(2,2.5),'pending',(1.5,2)),
        ('checkpoint',(1.5,2),'short',(1.5,2)),
        ('renew',(2,2.5),'short',(1.5,2)),
        ('checkpoint',(1.5,2),'outside',(1.5,2)),
        ('renew',(2,2.5),'outside',(1.5,2)),
        ('cross',(1.5,2),'outside',(1.5,2)),
        ('checkpoint',(1.5,2),'supported',(1.5,2)),
        ('renew',(2,2.5),'supported',(1.5,2)),
        ('cross',(1.5,2),'supported',(1.5,2)),
        ('checkpoint',(1.5,2),'remaining',(1.5,2)),
        ('checkpoint',(1.5,2),'doorway',(1.5,2)),
        ('checkpoint',(1.5,2),'approach',(1.5,2)),
        ('renew',(2,2.5),'remaining',(1.5,2)),
        ('renew',(2,2.5),'approach',(1.5,2)),
        ('cross',(1.5,2),'remaining',(1.5,2)),
        ('cross',(1.5,2),'approach',(1.5,2)),
        ('patrol',(1.5,2),'remaining',(1.5,2)),
        ('joint',(1.5,2),'remaining',(1.5,2)),
        ('joint',(1.5,2),'doorway',(1.5,2)),
        ('joint',(1.5,2),'approach',(1.5,2)),
        ('patrol',(1.5,2),'outside',(1.5,2)),
        ('v62',(1,),'staged',(1.5,2)),
        ('v62',(1,),'ordered_review',(1.5,2)),
        ('v62',(1,),'anchored',(1.5,2)),
        ('proactive',(1,),'staged',(1.5,2)),
        ('proactive',(1,),'ordered_review',(1.5,2)),
        ('joint',(1.5,2),'staged',(1.5,2)),
        ('joint',(1.5,2),'ordered_review',(1.5,2)),
    ]):
        if e in ('place','mixed') and not place:
            continue
        for c in levels:
            for t in thresholds:
                p=profile(m,c,e,t)
                if p not in BASELINES.values():
                    yield f'F{i+1:02d}-{c:g}-{t:g}',p
