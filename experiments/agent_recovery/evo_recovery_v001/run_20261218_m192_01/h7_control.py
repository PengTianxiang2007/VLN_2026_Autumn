"""Episode-local recovery. Use a supported direction and literal original suffix."""
from itertools import groupby

from .memory import uniform
from .runtime import Episode
from .m192_online import LiveMonitor
from .structured import obj, INT, TEXT

VERSION = 'M192-H7'

REVIEW = """Use the original English instruction and chronological front views. The LAST image is current.
If the expert would commit a clear mistake, identify the first corrective motion BEFORE seeing
any replacement. Otherwise leave it alone. Prior notes and proposed actions may be wrong.
Give a concrete fact in at most 16 words and a shown frame ID in evidence.
goal is the one-based index of the earliest remaining original requirement. Only mark a leading
step complete with evidence it occurred. Preserve order, repeated objects and approach direction.
Use goal 0 and action keep if already self-correcting, a turn is still viable, the route is
ambiguous or the robot can stop near the correct destination. A turn is not a crossing.
kind is route for any travel, stop only for stopping in place. test describes one required
visible event from the original text: traverse a particular exit or reach the correct landmark
instance and side. Seeing a landmark alone is not completion.
action is the single next physical motion needed from the current camera. left and right
rotate 15 degrees. turnaround means either turn direction to return along a known path.
forward attempts 25 cm and can fail. Use keep when no evidence supports a particular motion.
If an earlier external motion happened, check the new image. Don't repeat ineffective steps.
effect describes the immediate visible result expected in at most 10 words. reference is -1
unless a specific earlier image is essential to preserve a count, instance or approach."""

REVIEW_SCHEMA = obj(fact=TEXT, evidence=INT, goal=INT, kind=dict(enum=['route','stop']),
                    test=TEXT, action=dict(enum=['keep','left','right','turnaround','forward']),
                    effect=TEXT, reference=INT)

def directions(row):
    action = row['action']
    if action == 'keep':
        return ()
    return ('left','right') if action == 'turnaround' else (action,)


def letters(actions):
    return ''.join(a[0].upper() for a in actions)


def describe(actions):
    """Explain queued commands without pretending a forward attempt necessarily moves."""
    blocks = []
    for action, group in groupby(actions):
        count = len(list(group))
        if action == 'stop':
            blocks.append('STOP now' if not blocks else 'STOP')
        elif action == 'forward':
            blocks.append(f'try forward up to {count*25} cm')
        else:
            blocks.append(f'turn {action} {count*15} degrees')
    return ', then '.join(blocks)


def evidence_views(memory, frame, moves):
    """Up to eight images. Anchor the latest real choice and progress, then show the approach."""
    progress, history = memory['progress'], memory['temporal']
    ids = [frame]
    if moves:
        ids.extend([frame-1, frame-len(moves)])
    if memory['spatial']:
        fork = memory['spatial'][-1]
        ids.append(fork['at'])
        if fork['choice']:
            ids.append(fork['via'])
    ids.extend(progress['proof'][-1:])
    for entry in reversed(history[-2:]):
        if entry['fact']:
            ids.append(entry['evidence'])
    ids.append(history[-1]['start'])
    selected = list(dict.fromkeys(ids))[:8]
    rest = [i for i in range(frame) if i not in selected]
    return sorted(selected + (uniform(rest, 8-len(selected)) if len(selected)<8 else []))


class Recovery:
    def __init__(self, monitor, reader, expert, max_moves):
        self.monitor, self.ask, self.expert, self.max_moves = monitor, reader, expert, max_moves
        self.trace = monitor.trace

    def context(self, plan, moves):
        m, t = self.monitor.memory, self.trace
        p = m['progress']
        ids = evidence_views(m, t.frame, moves)
        data = dict(original=p['instruction'], goals=p['goals'], proof=p['proof'],
                    last_junction=m['spatial'][-1:] or None,
                    frame=t.frame, recent=letters(r['executed'] for r in t.rows[1:][-16:]),
                    external_since_alarm=letters(mv['action'] for mv in moves),
                    current_instruction=plan['instruction'])
        if moves:
            data['expected_change'] = moves[-1]['expect']
        return ids, data

    def _review(self, plan, moves, target=None):
        ids, data = self.context(plan, moves)
        m = self.monitor.memory
        data.update(observations=[dict(frame=r['evidence'], fact=r['fact'])
                                  for r in m['temporal'][-2:] if r['fact']],
                    pending=None if moves else describe(plan['actions']), fixed_test=target)
        if not moves and m['temporal'][-1]['stop']:
            arrival = m['progress']['arrival']
            data['stop_review'] = {k:arrival[k] for k in ('stage','assessment','cue') if k in arrival}
        row = self.ask(self.trace,'review',ids,data,REVIEW,schema=REVIEW_SCHEMA,
                       fixed_spacing=True)['answer']
        valid = (row['evidence'] in ids and 1 <= row['goal'] <= len(data['goals'])
                 and bool(row['test'].strip()))
        return row, ids, valid

    def lock(self, plan, reviews):
        """Lock the original requirement before requesting any alternate expert action."""
        m = self.monitor.memory
        # Escalate each uninterrupted off-route stretch once. Always hear a new STOP.
        row = m['temporal'][-1]
        skip = None
        if row['stop']:
            if m['progress']['arrival'].get('stage') == 'A':
                skip = 'on_route_distance_only'
        elif len(m['temporal']) > 1 and m['temporal'][-2]['alarm']:
            skip = 'same_unresolved_alert'
        if skip:
            ids = row['views']
            self.trace.event('locked', frame=self.trace.frame, target=None, release=True,
                             frames=ids, reason=skip)
            return dict(release=True, target=None, evidence=ids, support=[])
        row, ids, valid = self._review(plan, [])
        target = None
        needed = directions(row)
        # A corrective action already in the pending block is grounds for deferral.
        if not needed or any(a in needed for a in plan['actions']):
            valid = False
        if valid:
            i = row['goal']-1
            target = dict(id=i, span=self.monitor.memory['progress']['goals'][i],
                          kind=row['kind'], check=row['test'])
        self.trace.event('locked', frame=self.trace.frame, target=target,
                         release=not valid, frames=ids, reason=row['fact'])
        self.first = row, ids, valid
        return dict(release=not valid, target=target, evidence=ids,
                    support=[row['evidence']] if row['evidence'] in ids else [])

    def draft(self, plan, reviews, target, moves):
        row, ids, valid = self._review(plan, moves, target) if moves else self.first
        options = {'B':dict(instruction=plan['instruction'], history=[])}
        needed = directions(row) if valid else ()
        if valid:
            p = self.monitor.memory['progress']
            # Do not drop any goal lacking confirmation in the progress bank.
            start = min(row['goal']-1, len(p['proof']))
            remaining = ' '.join(p['goals'][start:])
            if remaining != plan['instruction'].strip():
                options['C'] = dict(instruction=remaining, history=[])
                ref = row['reference']
                if ('D' in self.expert.options and ref in ids and ref < self.trace.frame
                        and not moves):
                    options['D'] = dict(instruction=remaining, history=[ref])
        # Limit speculative decoding to two independent proposals and retain B after motion.
        physical = None
        if needed and row['effect'].strip() and len(moves)<self.max_moves and self.trace.left > 1:
            physical = dict(action=needed[0], expect=row['effect'], evidence=[row['evidence']])
        return dict(options=options, requested=list(options)[-2:], frames=ids,
                    needed=needed, physical=physical)

    def choose(self, plan, reviews, target, moves, draft, proposals):
        for label in ('D', 'C', 'B'):
            if label in proposals and proposals[label]['actions'][0] in draft['needed']:
                return label
        # A disputed nonterminal plan may self-correct. A committed STOP cannot.
        if draft['physical'] and (moves or plan['actions'][0] == 'stop'):
            return 'E'
        return 'B' if moves else 'A'


class RecoveryEpisode(Episode):
    version = VERSION
    thumbnails = False

    def _monitor(self, restored=None):
        self.monitor = LiveMonitor(self.trace, self.world.instruction, self.local)
        self.control = Recovery(self.monitor, self.local, self.expert, self.cfg.max_moves)

    def _boundary(self, frame, kind):
        self.monitor.boundary(frame, kind)
