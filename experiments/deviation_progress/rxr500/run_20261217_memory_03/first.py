"""M20. Decide from the observed path before writing the progress update."""
from core.evo_recovery import arrival, structured, structured_replay, simple

PROMPT = """You monitor an indoor robot partway through a real route. Ordered first-person images begin at the start and show progress up to now. Only the beginning of the instruction needs to have been completed. Check the sequence of rooms, turns, entrances and landmark instances actually traversed. Temporary camera turns and not seeing a future target are normal. Prior memory is fallible. F=forward attempt, L/R=turn.
First answer: is the path so far consistent with a correct prefix of the instruction? Answer Yes or No in aligned. An agent who left the destination, keeps repeating the same approach, turned into a different passage or continued past a required turn is off track. Use visible transitions, not intentions.
Give one short observation supporting the decision in fact (under 12 words) and the frame ID in evidence.
On the first review only, cuts gives each route subtask's last word number, in order, through the final stopping condition. Then keep those original goals fixed.
proof = list of frame IDs, one per completed leading goal. Keep earlier proof unless contradicted. Shorten when wrong. Do not count a visible door as entered. A proposed stop is required to confirm the stop condition.
forks = actual junctions or alternative entrances newly encountered or resolved since start. Often empty. For each record an image at, distinct exits by direction and landmark, one-based choice and a later image via showing the actual move. If unresolved use choice=via=0. Do not add an alternative based solely on a turn. Use only shown frame IDs for new evidence."""

def schema(initial):
    types = structured.SCHEMA['properties']
    keys = ['fact', 'evidence'] + (['cuts'] if initial else []) + ['proof', 'forks']
    return structured.obj(aligned=dict(enum=['Yes','No']), **{k:types[k] for k in keys})


def session(port, folder, log, prompt=PROMPT):
    ask = [structured_replay.qwen(port, folder, log, system=prompt, schema=schema(first))
           for first in (False,True)]
    return lambda ids, data: ask['words' in data](ids,data)


def monitor(memory, actions, ask, endpoint, *, read=True, local=False):
    if memory['temporal']:
        raise ValueError('Start fresh on each recording')
    for start,end,stop in simple.checkpoints(actions):
        if stop and memory['temporal']:
            yield arrival.terminal(memory,actions,start,end,endpoint,'M16')
            continue
        ids,data=structured.review_input(memory,actions,start,end,stop,read=read)
        if not local:
            ids=simple.route_views(actions,end)
        if stop:
            answer=ask(ids,data)
        else:
            x=ask(ids,data)
            answer=dict(x,verdict='off' if x['aligned']=='No' else 'ok')
        step=structured.update(memory,ids,data,answer,actions[:end])
        if stop:
            memory['progress']['arrival']=dict(frame=end,verdict=step['verdict'],views=ids)
        yield step
