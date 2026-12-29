"""Decision functions on one causal record, without identifiers or outcomes."""
from dataclasses import dataclass,replace


@dataclass(frozen=True)
class Rule:
    arm:str=''
    move:str='stable'
    endpoint:str='verified'
    persistence:str='base'
    margin:float=0.
    stop_margin:float=0.
    continuity:bool=True
    frontier:bool=False
    spatial_guard:bool=True


def crossed_context(r):
    info=r['info']
    return bool(r['advanced']>=2 and r['b'] and r['state']=='disputed' and
                info['distinct_places']>=2 and info['conflict_travel']>=5 and r['seg']>=2)


def movement(r,expert,p,answer):
    info=r['info']
    persistent=crossed_context(r) and r['route']>=0
    branch=info['confirmed_revisit'] and r['state']=='disputed' and r['b']
    if p.continuity:
        if (info['repeated_visits']>=3 and r['b']==2 and r['seg']>=3 and
                r['persistence']=='conflict_without_progress'):
            return 'persistent_without_motion'
        if persistent and not r['allow_return']:
            if p.persistence=='base' or (p.persistence=='strong' and r['route']>=1):
                return 'continued_past_conflict'
            if p.persistence=='checked' and answer and answer['error']>=p.margin:
                return 'continued_with_branch_evidence'
        if branch and r['seg']>=2:return 'unrequested_return'
    # Preserve native motion alarms unless a low-evidence single visit is
    # challenged by the memory review or a stricter delayed policy is requested.
    if r['alarm']:
        if (p.move=='corroborated' and not r['consecutive'] and not branch and
            not persistent and r['route']<1.5 and r['seg']<2):
            if not (answer and answer['error']>=p.margin):return ''
        if p.move=='delayed' and expert=='streamvln' and not r['consecutive']:
            if not (r['route']>=1.5 or branch or (answer and answer['error']>=p.margin)):return ''
        if p.move in ('stable','delayed','corroborated') and not r['seg'] and r['route']<1 and not branch:
            if answer and answer['error']<0:return ''
        return 'route_evidence'
    if p.move=='delayed' and r['consecutive'] and r['segment']:return 'confirmed_segment'
    if answer and answer['error']>=p.margin and r['advanced']>=2:
        if r['b']==2 and r['route']>=1 and (r['seg'] or r['route']>=1.5):
            return 'wrong_branch'
        if p.move=='sensitive' and r['seg']>=2 and r['b'] and info['conflict_travel']>=5 and r['route']>=1:
            return 'missed_transition'
    return ''


def stopped(r,expert,p,answer):
    info=r['info']
    specific=r['final'] in ('wrong','unfinished') or r['gap'] in ('substantial','incompatible')
    if expert=='streamvln':
        alert=r['verified']
    else:
        corroborated=bool(specific or r['seg'] or r['route']>=1.5 or r['g']>=2 or
                          (r['stage'] is not None and r['stage']>=0))
        alert=r['alarm'] and corroborated
    if p.endpoint=='inherited':alert=r['alarm']
    if p.spatial_guard and alert and r['near']=='here' and info['same_goal_label'] and not specific:
        if r['seg']==0 and not info['confirmed_revisit'] and r['g']<2:return ''
    if p.endpoint=='agreement' and alert and not r['verified'] and expert=='asena':
        # Both sequence-based and endpoint evidence should support challenging
        # a weak endpoint. This option deliberately gives up some recall.
        if not (specific or r['seg'] or r['route']>=1.5):return ''
    if (not alert and p.frontier and r['stage'] is not None and r['proposal']=='short'
        and r['near']=='ahead' and r['position'] in ('outside','wrong_place')
        and r['g']>=-1 and r['stage']>=.5 and info['same_goal_label']
        and info['goal_candidate'] is not None and info['advanced_since_goal']>0):
        # Repeated target cues after an observed approach may still be on the
        # other side of a required threshold. Require a separate stage signal.
        return 'continued_approach'
    if alert:
        if (p.endpoint=='cautious' and r['g']<1 and not r['seg'] and not info['left'] and
            answer and answer['distance']<p.stop_margin):
            return ''
        return 'verified_stop'
    if not answer or answer['distance']<p.stop_margin:return ''
    if r['position'] not in ('wrong_place','outside') or r['near']=='here':return ''
    if info['left'] and not r['allow_return'] and r['b'] and r['proposal']=='short':
        return 'left_goal_area'
    if (r['b'] and r['order']=='conflict' and r['proximity']=='far' and
        (r['route']>=1 or r['g']>=1)):
        return 'missing_last_transition'
    if p.endpoint=='sensitive' and r['proposal']=='short' and r['near']=='ahead' and r['g']>=-1:
        if r['b'] or r['final']=='unfinished' or info['same_goal_label']:
            return 'approach_not_complete'
    return ''


def decide(r,expert,rule,answer=None):
    if r['stalled']:reason='local_stall'
    elif r['stop']:reason=stopped(r,expert,rule,answer)
    else:reason=movement(r,expert,rule,answer)
    return dict(alarm=bool(reason),wide=bool(reason or r['wide']),reason=reason)


def needs(r,expert,rule):
    if not rule.arm or not r['eligible']:return False
    # On either side of the motion/STOP decision, only one scalar can
    # change an alarm. If both outcomes agree, do not call the model.
    values=[decide(r,expert,rule,dict(error=x,distance=x))['alarm'] for x in (-100,100)]
    return values[0]!=values[1]


def apply(r,expert,p):
    use=needs(r,expert,p)
    if use and r['extra'] is None:raise ValueError('Missing a required decision view')
    out=decide(r,expert,p,r['extra'] if use else None)
    return dict(**out,queried=use)
