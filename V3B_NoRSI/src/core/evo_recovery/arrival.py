"""One question per check. Judge the endpoint on its own images."""
from . import route_review, route_review_stop, simple, simple_replay, structured, structured_replay

BINARY_STOP = ('M16', route_review.VERSION)

# A STOP question should only resolve the final location.
STOP = """An indoor navigation expert proposes to stop now. Images follow its walk from the start to the current view. Judge the CURRENT location against the original instruction, even if it took a detour.
First answer the endpoint question: is the final room, landmark instance and stopping side correct to within a few steps? Use off for a different area, a remaining traversal or overshoot, ok for a plausible arrival and unclear for ambiguous evidence. A correct sequence up to the last turn does not imply arrival. Seeing a doorway is different from crossing it. Give the frame ID and a brief concrete fact about the final position.
Use only an actual frame ID. Keep the fact under 18 words."""

FIELDS = structured.SCHEMA['properties']
STOP_SCHEMA = structured.obj(**{k:FIELDS[k] for k in ('verdict','evidence','fact')})


def make_judge(version, port, folder, log):
    if version == route_review_stop.VERSION:
        return structured_replay.qwen(port, folder, log, system=route_review_stop.SYSTEM,
                                      schema=route_review_stop.SCHEMA)
    if version in BINARY_STOP:
        return simple_replay.qwen(port, folder, log)
    if version == 'M17':
        return structured_replay.qwen(port, folder, log, system=STOP, schema=STOP_SCHEMA)
    raise ValueError(version)


def terminal(memory, actions, start, end, ask, version):
    """The last proposed STOP is judged before updating, without reading progress claims."""
    if version == route_review_stop.VERSION:
        return route_review_stop.terminal(memory, actions, start, end, ask)
    p = memory['progress']
    ids = (route_review.stop_views(actions, start, end) if version == route_review.VERSION
           else simple.route_views(actions, end))
    data = dict(instruction=p['instruction'], start=start, end=end, proposed_stop=True,
                executed=''.join('SFLR'[a] for a in actions[start:end]))
    if version in BINARY_STOP:
        observation = p['observation']
        margin = ask(data['instruction'],ids,simple.WHOLE,f'Proposed STOP at frame {end}.')
        verdict = 'off' if margin > simple.STOP_MARGIN else ('ok' if margin < 0 else 'unclear')
        # A position check cannot attest to earlier tasks or a new branch choice.
        answer = dict(forks=[], proof=p['proof'], fact='', evidence=end, verdict=verdict)
    elif version == 'M17':
        answer = dict(ask(ids, data), forks=[], proof=p['proof'])
    else:
        raise ValueError(version)
    row = structured.update(memory, ids, data, answer, actions[:end])
    if version in BINARY_STOP:
        row['margin'] = margin
        p['observation'] = observation
    p['arrival'] = dict(frame=end, verdict=row['verdict'], views=ids)
    return row


def monitor(memory, actions, ask, endpoint, version):
    """A STOP-only recording also needs the initial goal split, in the same call."""
    if memory['temporal']:
        raise ValueError('Start a fresh memory for every recording')
    for start,end,stop in simple.checkpoints(actions):
        if stop and memory['temporal']:
            yield terminal(memory, actions, start, end, endpoint, version)
        else:
            frames,data=structured.review_input(memory, actions, start, end, stop)
            step=structured.update(memory,frames,data,ask(frames,data),actions[:end])
            if stop:
                memory['progress']['arrival']=dict(frame=end, verdict=step['verdict'], views=frames)
            yield step
