"""Development candidates for an additional, independent landmark judgement."""
from dataclasses import dataclass
import supported
from decisions import crossed_context
from core.evo_recovery.spatial import terms


@dataclass(frozen=True)
class Policy:
    redirect:bool=False
    veto:bool=False
    wider:bool=False
    role_check:bool=False


PANEL={'M16':Policy(redirect=True),
       'M17':Policy(redirect=True,veto=True),
       'M18':Policy(redirect=True,veto=True,wider=True),
       'M19':Policy(redirect=True,veto=True,role_check=True)}


def decision(r,expert,p,margin):
    parent=supported.apply(r,expert,supported.PANEL['M13'])
    if not p:return parent
    m=r['landmarks']
    v=m['target']
    reason=parent['reason']
    possible_goal=not p.role_check or r['goal_role'] in ('direct','final_transition')
    if r['stalled']:return parent
    if not r['stop']:
        if p.veto and reason=='route_evidence' and margin<=-1 and r['seg']<2 and (
                m['approach'] or r['route']<1):
            reason=''
        if not reason and p.redirect and margin>=1:
            if possible_goal and m['departed'] and r['b'] and r['route']>=0:reason='departed_with_conflict'
            elif (crossed_context(r) and not r['allow_return'] and r['route']>=0
                    and len(m['turns']) and r['info']['conflict_windows']>=2):
                reason='disputed_after_turn'
            elif (p.wider and r['seg']>=2 and r['b'] and r['advanced']>=2
                    and not r['allow_return'] and margin>=2):
                reason='branch_review'
    else:
        specific=r['final'] in ('wrong','unfinished') or r['gap'] in ('substantial','incompatible')
        outside=r['position'] in ('outside','wrong_place')
        # A fallback word from early in the instruction (e.g. an initial
        # hallway) is not a sighting of an unrecognised final landmark.
        if p.veto and reason=='continued_approach':
            if not possible_goal or not v or not set(terms(v['label'])).intersection(r['info']['goal_terms']):
                reason=''
        if (p.veto and reason and margin<=-1 and r['seg']==0 and not m['departed']
                and not r['info']['confirmed_revisit'] and r['g']<2 and
                (m['approach'] or (not specific and r['route']<1))):
            reason=''
        if not reason and p.redirect and not parent['alarm'] and outside and margin>=1:
            if possible_goal and m['departed'] and (r['b'] or r['near']!='here'):reason='passed_landmark'
            elif p.wider and margin>=2 and not m['approach'] and r['near']!='here' and (
                    r['g']>=0 or r['b'] or r['seg'] or specific):
                reason='unresolved_endpoint'
    return dict(alarm=bool(reason),wide=bool(reason or r['wide']),reason=reason,queried=False)


def can_change(r,expert,p):
    return (decision(r,expert,p,-100)['alarm']!=decision(r,expert,p,100)['alarm'])


def apply(r,expert,p):
    use=r['available'] and can_change(r,expert,p)
    if use and r['margin'] is None:raise ValueError('Required judgement is missing')
    out=decision(r,expert,p,r['margin'] if use else 0.)
    return dict(out,queried=use)


def needs(r,expert):
    from choose import finalists
    return any(can_change(r,expert,PANEL[v]) for v in finalists())
