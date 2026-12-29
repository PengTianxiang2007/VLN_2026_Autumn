"""Episode-local recovery. A grounded repair followed by an independent read of actual actions."""
from itertools import groupby

from .memory import uniform
from .runtime import Episode
from .m192_online import LiveMonitor
from .structured import obj, INT, TEXT

VERSION = 'M192-H9'

REVIEW = """Recover an indoor navigator only from a concrete route error. The last image is the current view.
Read the original route and the real progress in chronological order. Prior facts, choices and
proof can be wrong. A visible door is not a crossing, forward attempts can be blocked.
fact: in at most 18 words state the clearest mismatch with a required room, branch, side or action.
evidence: a displayed frame ID. goal: index of the next unmet original requirement, counting from 1.
Use goal=0 and an empty resume to leave a plausible plan alone. Do so for a temporary detour,
a missing distant landmark, a turn in the right direction, or a plausible stop near the destination.
The pending block has NOT happened. A turn alone does not mean the robot will enter a room.
After an external step, reorient with respect to the latest image and check the expected change.
kind: route for all movement, including approach to a stopping point. stop only for stopping in place.
test: briefly state the next verifiable event in the ORIGINAL route. Require a crossing, reaching
a particular side of an object or stopping by it. Merely seeing a landmark is never enough.
resume: issue ONE short complete command starting in the last image. Tell the agent how to face
the right exit, then retain ALL remaining requirements in order including the precise stop.
Anchor turns to this camera, resolve counts only with evidence, preserve references and negations.
Do not invent unseen connections. Use an empty command when uncertain. reference: -1 unless one
specific earlier frame is needed by the expert for a referent or approach."""

REVIEW_SCHEMA = obj(fact=TEXT, evidence=INT, goal=INT, kind=dict(enum=['route','stop']),
                    test=TEXT, resume=TEXT, reference=INT)

SELECT = """The last image is the current view. Read the ORIGINAL route and locate the robot using the
ordered views. The route and images take precedence over any edited text or earlier claim.
cue: state the correct immediate movement and its visible landmark in at most 15 words.
evidence: use the actual ID of the image supporting this cue, never a placeholder like -1.
valid: is the edit faithful to the remaining route? Reject a change to the order, reference
side, object instance, count, negation, or the precise final stopping location and relation.
choice: look at the FIRST EXECUTABLE ACTION in each option. If the cue is straight ahead,
prefer a plan trying forward. A proposed left turn really turns left even if its command
says 'straight'. Turns alone cannot establish that the robot will cross an entrance.
Preserve A if it is already heading back to the route, the current plan is still viable,
a stop is plausible near the destination, or a contradiction is uncertain.
Only replace a clear error. B restarts the current instruction. C uses the edit.
D adds an earlier view to the same edit for a necessary visual reference.
If no proposal heads out of a clearly wrong branch, take one available step L or R
(turn 15 degrees), or F (try forward 25 cm), then reobserve. Hand back promptly.
effect: briefly state what the chosen action should visibly change."""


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
        if valid and row['resume'].strip():
            remaining = row['resume'].strip()
            if remaining != plan['instruction'].strip():
                options['C'] = dict(instruction=remaining, history=[])
                ref = row['reference']
                if ('D' in self.expert.options and ref in ids and ref < self.trace.frame
                        and not moves):
                    options['D'] = dict(instruction=remaining, history=[ref])
        # Limit speculative decoding to two independent proposals and retain B after motion.
        return dict(options=options, requested=list(options)[-2:], frames=ids, physical=None)

    def choose(self, plan, reviews, target, moves, draft, proposals):
        ids, data = self.context(plan, moves)
        options = {k:dict(command=v['instruction'], frames=v['frames'], actions=describe(v['actions']))
                   for k,v in proposals.items()}
        if not moves:
            options = dict(A=dict(actions=describe(plan['actions'])), **options)
        can_move = len(moves) < self.max_moves and self.trace.left > 1
        allowed = list(options) + (['L','R','F'] if can_move else [])
        data.update(options=options, allowed=allowed)
        schema = obj(cue=TEXT, evidence=INT, valid=dict(type='boolean'),
                     choice=dict(enum=allowed), effect=TEXT)
        reply = self.ask(self.trace,'choose',ids,data,SELECT,schema=schema,
                         fixed_spacing=True)['answer']
        choice = reply['choice']
        # Never revive the stale queue after moving, even if no edit is defensible.
        fallback = 'B' if moves else 'A'
        if choice not in allowed or reply['evidence'] not in ids:
            return fallback
        if choice in ('C','D') and not reply['valid']:
            return fallback
        if not moves and choice in proposals:
            # A longer version of a still valid pending block supplies no evidence
            # that breaking the expert's state will improve the next action.
            if all(a == b for a,b in zip(plan['actions'], proposals[choice]['actions'])):
                return 'A'
        if choice in ('L','R','F'):
            action = {'L':'left','R':'right','F':'forward'}[choice]
            draft['physical'] = dict(action=action, expect=reply['effect'],
                                     evidence=[reply['evidence']])
            return 'E'
        return choice


class RecoveryEpisode(Episode):
    version = VERSION
    thumbnails = False

    def _monitor(self, restored=None):
        self.monitor = LiveMonitor(self.trace, self.world.instruction, self.local)
        self.control = Recovery(self.monitor, self.local, self.expert, self.cfg.max_moves)

    def _boundary(self, frame, kind):
        self.monitor.boundary(frame, kind)
