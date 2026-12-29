"""Early warnings when the language reading and the route images corroborate one another."""
from bind import E, load
parent = load(E, 'choices')
BASELINES, candidates, profile = parent.BASELINES, parent.candidates, parent.profile
EARLY = ('agreement', 'repeat_segment', 'progress_guard', 'pending_turn',
         'no_advance', 'independent', 'strong_check', 'sustained')
CONFIRM = ('coupled', 'second_window', 'recheck', 'two_readings', 'grounded')


def motion(x, method):
    if method == 'advance_asena':
        if (x['movement'] and x['trail'] and x['trail'][-1]['t']==x['t'] and
                x['trail'][-1]['track'] >= 3 and x['route_check'] >= 2 and
                x['trail'][-1]['cross'] is not None and x['trail'][-1]['cross'] >= -3):
            return 10.
        return parent.motion(x, 'v62')
    if method not in EARLY + CONFIRM:
        return parent.motion(x, method)
    if x['stalled']:
        return 10.
    trail = x['trail']
    score = x['route_check']
    unresolved = x['n_seg'] > 0
    segment = x['flags']['segment']
    recent = x['votes'] >= 2
    current = bool(x['movement'] and trail and trail[-1]['t'] == x['t'])
    stalled_progress = x['since_progress'] >= 8
    fresh_conflict = (current and trail[-1]['track'] >= 2 and score >= 2)
    joint = x['flags']['dual'] and score >= .5
    strong = x['base']==2 and x['raw'] == 2
    # The original high-confidence branch remains available. No escalation
    # from a single unverified route opinion or a repeated clause alone.
    accept = segment and recent
    if method == 'agreement':
        accept |= joint
    if method == 'repeat_segment':
        accept |= joint and (unresolved or strong)
    if method == 'progress_guard':
        accept |= joint and (unresolved or stalled_progress)
    if method == 'pending_turn':
        accept |= joint and (strong or segment)
        accept |= fresh_conflict and x['raw'] > 0
    if method == 'no_advance':
        accept |= joint and (stalled_progress or segment)
        accept |= fresh_conflict and stalled_progress and unresolved
    if method == 'independent':
        accept |= (segment or strong) and x['flags']['dual'] and score >= 1
        accept |= fresh_conflict and (unresolved or x['raw'] > 0)
    if method == 'strong_check':
        accept |= joint and (segment or strong)
        accept |= (fresh_conflict and stalled_progress and
                   (unresolved or x['raw'] > 0 or trail[-1]['track'] >= 3))
    if method == 'sustained':
        accept |= joint and (recent or stalled_progress or segment)
        accept |= strong and x['raw_strength'] >= 3 and score >= 1
    if method in CONFIRM:
        # Require two conflicting segments, or a new strong warning backed
        # by an earlier raw warning. A reset of prefix progress buys time.
        reinforced = strong and x['raw_strength'] >= 3
        second = x['n_seg'] >= 2
        wait = 16 if method == 'second_window' else 8
        if x['since_progress'] >= wait:
            accept |= joint and (second or reinforced)
            if method == 'recheck':
                accept |= fresh_conflict and unresolved
            if method in ('coupled', 'second_window'):
                accept |= fresh_conflict and second
            if method in ('two_readings', 'grounded'):
                accept = ((segment and recent) or
                          (joint and second and (method=='two_readings' or score >= 1)) or
                          (reinforced and score >= 1.5) or (fresh_conflict and second))
    return 10. if accept else -10.


def score(x, p):
    if not x['stop']:
        return motion(x, p['motion'])
    if p['end']=='explicit' and not x['stalled']:
        proof = (x['final'] in ('wrong','unfinished') or x['gap'] in ('substantial','incompatible')
                 or (x['off'] and x['arrival']['global'] >= 2)
                 or (x['n_seg'] >= 2 and x['arrival']['global'] >= 0))
        return parent.terminal(x, 'pending') if proof else -10.
    return parent.terminal(x, p['end'])


def alarm(x, p):
    return score(x, p) >= p['threshold' if x['stop'] else 'cutoff']


def requirements(p):
    use = dict(p)
    if p['motion'] in EARLY + CONFIRM + ('advance_asena',):
        use['motion'] = 'joint'
    if p['end']=='explicit':
        use['end']='pending'
    return parent.requirements(use)
