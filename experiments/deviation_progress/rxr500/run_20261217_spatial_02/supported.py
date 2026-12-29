"""Lower-risk movement policies, with no added language-model calls.

The temporal, geometric and instruction features are all prefix-local. The
primary M9 is frozen separately. No identifiers, replay lengths or labels.
"""
from dataclasses import dataclass
from panel import PANEL as original
from decisions import apply as previous, crossed_context, stopped, replace


@dataclass(frozen=True)
class Support:
    motion: str
    terminal: str
    asena: str='M11'
    memory: bool=True
    arm: str=''


PANEL={
    # Preserve a clear original alarm. Only strong spatial evidence can
    # promote an additional one. Compare the two endpoint policies.
    'M12': Support('preserve','specific'),
    'M13': Support('new_evidence','corroborate'),
    'M14': Support('two_sources','corroborate'),
}
DEVELOPMENT_ONLY={'M15':Support('consensus','both',asena='M6')}
CONTROLS={'M13_no_map':replace(PANEL['M13'],memory=False)}
ALL={**PANEL,**CONTROLS}


def moving(r,p):
    if p.memory:
        q=r['info']
        conflict=bool(r['b'] and r['state']=='disputed' and r['seg']>=2)
        if conflict and q['confirmed_revisit'] and not r['allow_return']:
            return 'conflicting_return'
        if (r['persistence']=='conflict_without_progress' and q['repeated_visits']>=3
            and r['consecutive']):
            return 'blocked_with_conflict'
        # A track check is admissible for this promotion only at the current
        # checkpoint. Three reports over one view do not count as travel.
        fresh=(r['past_t']==r['t'] and r['track'] is not None and r['track']>=1)
        if (p.motion=='new_evidence' and not r['allow_return'] and crossed_context(r)
            and q['conflict_windows']>=3 and q['conflict_travel']>=10
            and r['route']>=0 and (fresh or r['consecutive'])):
            return 'continuing_on_disputed_route'
    if p.motion in ('preserve','new_evidence'):
        if not r['alarm']:return ''
        if p.motion=='new_evidence' and not r['seg'] and r['route']<1 and not r['consecutive']:
            return ''
        return 'route_evidence'
    if p.motion not in ('two_sources','consensus'):raise ValueError(p.motion)
    if r['consecutive'] and (p.motion=='two_sources' or r['alarm'] or r['route']>=1):
        return 'repeated_segment'
    if (r['alarm'] and r['advanced']>=2 and r['route']>=1.5 and
        (p.motion=='two_sources' or r['seg']>=2)):
        return 'supported_route'
    return ''


def endpoint(r,p):
    # Evidence of proximity is a guard against penalising harmless final
    # orientation. Preserve explicit unfinished transitions as contradictory.
    specific=r['final'] in ('wrong','unfinished') or r['gap'] in ('substantial','incompatible')
    rule=replace(original['M11'],spatial_guard=p.memory,frontier=False)
    verify=stopped(r,'streamvln',rule,None)
    if p.terminal=='specific':return verify
    if p.terminal=='both':return verify if r['alarm'] else ''
    if p.terminal!='corroborate':raise ValueError(p.terminal)
    if verify:
        if r['alarm'] or (specific and r['position'] in ('outside','wrong_place') and
                            (r['near']=='ahead' or r['seg'] or r['g']>=1)):
            return verify
    elif r['alarm'] and r['near']!='here' and r['b']==2:
        # Global-only dissent requires a second source. A previous goal cue
        # can be a different instance and cannot trigger an alert in isolation.
        gone=p.memory and r['info']['left'] and not r['allow_return']
        if r['seg'] and r['g']>=1 and (gone or r['route']>=1.5):
            return 'endpoint_after_conflict'
    return ''


def apply(r,expert,p):
    if expert=='asena':
        rule=original[p.asena]
        if not p.memory:
            rule=replace(rule,continuity=False,frontier=False,spatial_guard=False)
        return previous(r,expert,rule)
    if expert!='streamvln':raise ValueError(expert)
    reason='local_stall' if r['stalled'] else (endpoint(r,p) if r['stop'] else moving(r,p))
    return dict(alarm=bool(reason),wide=bool(reason or r['wide']),reason=reason,queried=False)
