"""E. Keep v84's repeated evidence. A visual route opinion alone cannot trigger."""
import importlib.util
from cohorts import PREVIOUS


spec=importlib.util.spec_from_file_location('previous_rules', PREVIOUS/'choices.py')
original=importlib.util.module_from_spec(spec)
spec.loader.exec_module(original)
BASELINES=original.BASELINES
profile=original.profile
candidates=original.candidates
MOTION={'segment_vote','route_agreement','fresh_segment','successive_strong','two_sources'}


def motion(x, method):
    if method not in MOTION:
        return original.motion(x,method)
    if x['stalled']:
        return 10.
    # A second warning may come from a different part of the same segment.
    segment=x['flags']['segment']
    repeated=x['votes']>=2
    default=segment and repeated
    if method=='successive_strong':
        # No route confidence or historical checkpoints needed here.
        accept=segment and x['continuous']>=2
    elif method=='segment_vote':
        accept=default or (x['flags']['dual'] and repeated and x['n_seg']>0)
    elif method=='route_agreement':
        accept=default or (x['flags']['dual'] and x['route_check']>=1.5)
    elif method=='fresh_segment':
        accept=default or (segment and x['route_check']>=1)
    else:
        accept=default or (x['flags']['dual'] and repeated and x['route_check']>=0)
    return 10. if accept else -10.


def terminal(x, method):
    if method!='verified':
        return original.terminal(x,method)
    if x['stalled']:
        return 10.
    # An isolated uncertain endpoint should not decide the trajectory.
    specific=(x['final'] in ('wrong','unfinished') or
              x['gap'] in ('substantial','incompatible'))
    evidence=specific or x['n_seg']>=2 or x['arrival']['global']>=2
    return original.terminal(x,'pending') if evidence else -10.


def score(x,p):
    return terminal(x,p['end']) if x['stop'] else motion(x,p['motion'])


def alarm(x,p):
    return score(x,p)>=p['threshold' if x['stop'] else 'cutoff']


def requirements(p):
    use=dict(p)
    if p['end']=='verified':
        use['end']='pending'
    if p['motion'] in MOTION:
        use['motion']=('consecutive' if p['motion'] in ('successive_strong','segment_vote')
                       else 'cross')
    return original.requirements(use)
