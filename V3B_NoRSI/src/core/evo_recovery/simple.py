"""Episode-local supervision. The only visual operation is sending recorded RGB to Qwen."""
from math import isfinite

VERSION = "M13-simple"
ROUTE_MARGIN = 1.0
STOP_MARGIN = 1.5

TRACK = """You monitor an indoor robot partway through a real route. Ordered first-person images begin at the start and show progress up to now. Only the beginning of the instruction needs to have been completed. Check the sequence of rooms, turns, entrances and landmark instances actually traversed. Temporary camera turns and not seeing a future target are normal. Based on visible transitions, is the path so far consistent with a correct prefix of the instruction? Answer Yes or No only."""

WHOLE = """The images show key moments in the agent's path from start to its STOP proposal, in chronological order. Check progress in the SAME sequence as the route description. Distinguish repeated similar locations using the approach. Focus on where the camera ended, not on whether it took a perfect route. This is indoor walking. Within a few steps of the intended spot is good. Would you accept this as successful navigation? Answer Yes or No only."""


def checkpoints(actions):
    """Use archived frame boundaries without a second reader. STOP has priority."""
    previous = boundary = 0
    for end in range(len(actions) + 1):
        if end < len(actions) and actions[end] == 0:
            yield previous, end, True
            return
        elapsed = end - boundary
        forward = actions[boundary:end].count(1)
        if forward >= 5 or (elapsed >= 12 and forward) or elapsed >= 18:
            boundary = end
            if actions[previous:end].count(1) >= 8 or end - previous >= 18:
                yield previous, end, False
                previous = end


def route_views(actions, end):
    """Sample the executed prefix. Forward attempts get more coverage than turns."""
    frames = [0]
    for t, action in enumerate(actions[:end], 1):
        frames.extend([t] * (3 if action == 1 else 1))
    return sorted({frames[round(i * (len(frames) - 1) / 7)] for i in range(8)})


def monitor(memory, actions, ask):
    """One Qwen request per checkpoint. Yield the corresponding memory entry."""
    timeline = memory["timeline"]
    if timeline:
        raise ValueError("Replay requires a fresh episode")
    for start, end, stop in checkpoints(actions):
        frames = route_views(actions, end)
        question = WHOLE if stop else TRACK
        context = (f"Proposed STOP at frame {end}." if stop else
                   f"Current frame {end}. No stop has been proposed.")
        margin = ask(memory["instruction"], frames, question, context)
        if not isfinite(margin):
            raise ValueError("Invalid Qwen response")
        conflict = margin > (STOP_MARGIN if stop else ROUTE_MARGIN)
        previous_conflict = bool(timeline) and timeline[-1]["conflict"]
        alarm = conflict and (stop or previous_conflict)
        entry = dict(start=start, end=end, executed="".join("SFLR"[a] for a in actions[start:end]),
                     views=frames, stop=stop, margin=margin, conflict=conflict, alarm=alarm,
                     reason=("stop" if stop else "route") if alarm else None)
        timeline.append(entry)
        yield entry
