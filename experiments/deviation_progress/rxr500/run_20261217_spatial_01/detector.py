"""Causal, read-only alarm policies. No trajectory identifiers or future information."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Profile:
    prompt: str = ''
    moving: bool = True
    endpoint: str = ''
    threshold: float = 3.
    step_threshold: float = 1.
    veto: float = -100.
    guard: bool = False
    min_route: float = 1.


def continuity(rows, r, forward):
    """Compare a *new* view to earlier readings of the same unresolved requirement."""
    if r['stop'] or not (r['b'] and r['state']=='disputed'):return ''
    run=[r]
    for p in reversed(rows):
        if (not p['b'] or p['active']!=r['active'] or p['state']!='disputed'
            or p['anchor']!=r['anchor'] or p['stop']):break
        run.append(p)
    # Rotation, textureless imagery and unconfirmed loop proposals cannot
    # individually imply a wrong branch. Require persistent route conflict.
    if len(run)>=3 and r['b']==2 and r['seg']>=3:
        start=run[2]['t']
        if sum(v['advanced'] for v in run[:2])==0 and forward(start,r['t'])>=6:
            return 'conflict_without_progress'
    if (len(run)>=2 and r['seg']>=2 and r['route']>=0 and
        r['place']!=run[1]['place'] and min(r['advanced'],run[1]['advanced'])>=2):
        return 'conflict_after_travel'
    return ''


def annotate(r,previous,actions):
    r['persistence']=continuity(previous,r,lambda a,b:actions[a:b].count(1))
    return r


def detect(r, profile):
    """One decision on current evidence. Weak status is never a strict alarm by itself."""
    q=r['extra'] if profile.prompt else None
    reason='local_stall' if r['stalled'] else 'inherited' if r['alarm'] else ''
    if not r['stop']:
        if not reason and profile.moving:
            reason=r['persistence']
        if not reason and q is not None and q>=profile.step_threshold:
            if r['revisit'] and r['state']=='disputed' and r['b']:
                reason='conflicting_return'
            elif r['advanced']>=2 and r['b']==2 and r['route']>=profile.min_route:
                reason='branch_conflict'
    elif r.get('eligible',q is not None) and not r['stalled']:
        specific=(r['final'] in ('wrong','unfinished') or r['gap'] in ('substantial','incompatible'))
        uncertain=(r['g']<2 and r['seg']==0 and not r['goal_left'] and not r['revisit'])
        if profile.guard and reason and uncertain and not specific and r['route']<1.5:
            # A lone stop claim without a grounded outstanding transition.
            # Strong global or segment evidence was handled above.
            if r['near'] in ('here','ahead','unclear') and r['state']!='disputed':
                reason=''
        if reason and profile.veto>-100 and q is not None and q<profile.veto and uncertain:
            reason=''
        if not reason and q is not None and q>=profile.threshold and r['near']!='here':
            if (r['b']>=1 and r['goal_left'] and not r['allow_return'] and
                r['position'] in ('wrong_place','outside')):
                reason='possible_overshoot'
            elif profile.endpoint in ('specific','broad') and r['b']>=1:
                if r['proximity']=='far' and (r['order']=='conflict' or (specific and r['near']=='ahead')):
                    reason='unfinished_transition'
                elif profile.endpoint=='broad' and r['b']==2 and r['near']=='ahead' and specific:
                    reason='wrong_stop'
    return dict(alarm=bool(reason),wide=bool(reason or r['wide']),reason=reason)


def can_change(r,profile):
    """Skip a binary probe if every possible margin gives the same decision."""
    if not profile.prompt or not r['eligible']:return False
    a=detect(dict(r,extra=-1e5),profile)
    b=detect(dict(r,extra=1e5),profile)
    return a['alarm']!=b['alarm']


PANEL={
    'M1':Profile(),
    'M2':Profile('spatial',endpoint='specific'),
    'M3':Profile('spatial',endpoint='specific',guard=True),
    'M4':Profile('spatial',endpoint='specific',guard=True,veto=2.),
    'M5':Profile('spatial',endpoint='specific',guard=True,min_route=0.,threshold=2.),
    'M3_uniform':Profile('uniform',endpoint='specific',guard=True),
    'M3_no_probe':Profile(guard=True),
    'M3_no_continuity':Profile('spatial',endpoint='specific',guard=True,moving=False),
}
PRIMARY='M3'


def any_question(r):
    return any(can_change(r,p) for p in PANEL.values())
