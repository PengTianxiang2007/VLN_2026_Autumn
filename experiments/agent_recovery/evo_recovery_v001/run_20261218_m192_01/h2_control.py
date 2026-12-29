"""Episode-local recovery. A grounded repair followed by an independent read of actual actions."""
from .memory import uniform
from .runtime import Episode
from .m192_online import LiveMonitor
from .structured import obj, INT, TEXT

VERSION = 'M192-H2'

REVIEW = """You repair a frozen indoor navigation expert using chronological front views. The final Frame is NOW.
Reconstruct the original route in order. Match the actual rooms and exits to the ORIGINAL text.
A prior progress note or branch choice can be wrong. Seeing an entrance is not crossing it.
F means up to 25 cm attempted forward. L and R turn 15 degrees. The pending plan has not run.
First give one concrete fact about where the agent is now and cite a shown frame in evidence.
goal is the one-based index of the next unmet original requirement. Use goal=0 if the current
plan is viable, the evidence is weak or STOP is plausible within three metres in the correct area.
An upcoming landmark out of view is not evidence of an error. If the expert has already turned
back toward the right path, leave it alone. After external motion the prior plan cannot run.
For a positive mismatch, lock the next original event to test. kind is route for ANY required
travel, crossing, turn or approach, even inside the last clause. Use stop only if the sole event
left is stopping where the agent already is. test must describe an observable condition for the
correct event, never mere visibility or an expectation that the expert follow a proposed edit.
Write resume as ONE complete, concise instruction for someone starting in the last image with
NO previous context. Start with the immediate correct direction and a distinctive visible landmark.
If the agent passed the target, specify how to turn back and stop on reaching the original instance.
Preserve every still required step, their order, earlier referents, ordinal, negation and exact
stopping condition. Use the original frame of reference to interpret turns. Do not repeat completed
steps, guess unseen connections or refer to frame numbers. If no safe command, leave resume empty.
Use reference=-1 unless a specific earlier image is essential to interpret the command."""

REVIEW_SCHEMA = obj(fact=TEXT, evidence=INT, goal=INT, kind=dict(enum=['route','stop']),
                    test=TEXT, resume=TEXT, reference=INT)

SELECT = """Independently verify a navigation repair against the original instruction and ordered images.
First locate the CURRENT view (the last image) in the route and identify the required exit or
stopping place. Earlier annotations can be mistaken. cue states the concrete visual evidence.
Compare the actual imminent action blocks from the same camera. L/R turn 15 degrees, F attempts
up to 25 cm forward, S would end this task now. A is the existing plan. B restarts the current
instruction at this view. C starts here with a remaining command. D adds a real reference view.
Set valid only when the edit preserves every remaining part of the original task including order,
side, instance, count, negation and STOP. Do not accept a stale approach, a shortcut to a similar
object or a contradicted heading. A proposal with only turns cannot prove a crossing.
Choose A when there is no concrete reason to intervene, when it is recovering, or stopping near
the correct location within about three metres. Otherwise choose a restart that resolves the
specific error, paying attention to where the actions lead. Do not allow STOP far from the correct
room, or motion into an already excluded exit, just because the expert proposed it. Prefer the
original plan when equally plausible. A change of actions alone proves nothing.
If none is viable and L/R/F is listed, choose a SINGLE physical action to face the supported
branch or return to the last known junction. Recheck the effect of any preceding external step.
Return control to the expert as soon as a faithful proposal is viable. Never send the old queue
after moving. Cite one of the shown frame IDs. Give the next expected visible effect briefly."""


def letters(actions):
    return ''.join(a[0].upper() for a in actions)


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
                    pending=None if moves else letters(plan['actions']), fixed_test=target)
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
        options = {k:dict(command=v['instruction'], frames=v['frames'], actions=letters(v['actions']))
                   for k,v in proposals.items()}
        if not moves:
            options = dict(A=dict(actions=letters(plan['actions'])), **options)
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
