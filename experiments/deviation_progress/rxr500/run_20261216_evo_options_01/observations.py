"""A causal view of the supervision record. Nothing in this module reads scores."""
from collections import deque
from cohorts import GUARD
from policies import flow, route_score


def augment(item, win, notes, place):
    x = dict(item)
    x['route_check'] = route_score(x)
    x['counter'] = notes.get('progress')
    if x['stop']:
        x['nearby'] = win.get('proximity',{}).get('location')
        x['stop_text'] = win['read']['stop']
        x['close'] = notes.get('close')
        if place:
            assert place['t'] == x['t']
            x['match'] = place['match']
            x['remaining'] = place['remaining']
    return x


def pending(x,scores):
    """Only a later, still unexecuted decision can confirm an earlier hint."""
    x['prior_checks']=tuple(scores)
    if not x['stop']:
        x['hint']=(x['route_check']+(1 if x['flags']['dual'] else -1)
                   if x['base'] and not x['stalled'] else -10)
        scores.append(x['hint'])
    return x


def observe(history, case, extra):
    # Only an observation on the current boundary can supply a new vote.
    landmarks = {r['t']:r for r in extra.get('ledger',[])}
    recent = deque(maxlen=3)
    checks = deque([-10,-10],maxlen=2)
    for w,x in zip(history,flow(history,case,extra)):
        t = w['end']
        assert t == x['t']
        current = augment(x,w,landmarks.get(t,{}),extra.get('place') if x['stop'] else None)
        if not x['stop']:
            recent.append(int(x['base']>0))
            current['votes'] = sum(recent)
        yield pending(current,checks)
