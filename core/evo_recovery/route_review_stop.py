"""M119. Inspect the last approach at the scale of one stopping radius."""
from . import simple, structured

VERSION = 'M119'
# OpenNav-100 and RxR here use the same 25 cm forward action and 3 m tolerance.
# Count attempts to bound the window. No claim is made about actual translation.
APPROACH_ATTEMPTS = 12

SYSTEM = """Review the last approach to a proposed indoor stopping point.
The images are chronological first-person views. The task allows normal stopping
tolerance up to about three metres of walkable distance. A forward command F is
at most 0.25 m and can be blocked. L and R turn 15 degrees. Use apparent size
change, floor space, furniture and door frames for scale. Compare the remaining
approach to the camera's recent visible translation. An object filling one edge
or just behind may be close. A distinct required room beyond another room, a wall
in the way, or a target still across a large room is different. Do not turn
absence into a positive mismatch. An approach to the wrong object of a repeated
type is not arrival. Judge distance to a walkable location consistent with the
final requirement, not distance to the centre of a piece of furniture.
Return JSON: goal is a short verbatim quote of the last requirement, cue is one
visible fact about the intervening space. assessment is "nearby" if evidence
places this camera within a few ordinary steps of the correct stopping area,
"substantial" if it would still take more than the tolerance to approach,
"incompatible" for a positively identified different location or approach, or
"uncertain" when the remaining walk is ambiguous. Keep each answer concise."""

VERDICTS = {'nearby': 'ok', 'substantial': 'off', 'incompatible': 'off', 'uncertain': 'unclear'}
SCHEMA = structured.obj(goal=structured.TEXT, cue=structured.TEXT,
                        assessment=dict(type='string', enum=list(VERDICTS)))


def approach(instruction, executed):
    """Take the same chronological RGB sample as the baseline over a shorter prefix."""
    forward = [i for i, action in enumerate(executed) if action == 1]
    start = forward[-APPROACH_ATTEMPTS] if len(forward) >= APPROACH_ATTEMPTS else 0
    recent = executed[start:]
    frames = [start + i for i in simple.route_views(recent, len(recent))]
    data = dict(instruction=instruction, start=start, current=len(executed),
                executed=''.join('SFLR'[action] for action in recent))
    return frames, data


def terminal(memory, actions, start, end, ask):
    p = memory['progress']
    frames, question = approach(p['instruction'], actions[:end])
    result = ask(frames, question)
    verdict = VERDICTS[result['assessment']]
    # The approach may overlap earlier intervals. Only add newly executed actions.
    event = dict(start=start, end=end, proposed_stop=True,
                 executed=''.join('SFLR'[a] for a in actions[start:end]))
    answer = dict(forks=[], proof=p['proof'], fact=result['cue'], evidence=end, verdict=verdict)
    row = structured.update(memory, frames, event, answer, actions[:end])
    # This is an opinion about the current position, supported by the set of views.
    # It cannot certify earlier clauses, even when the model says 'nearby'.
    p['arrival'] = dict(frame=end, views=frames, verdict=verdict, **result)
    return row
