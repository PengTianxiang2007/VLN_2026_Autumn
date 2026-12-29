"""M24. Separate the visible change from the decision about the unfinished route."""
from core.evo_recovery import arrival,simple,structured,structured_replay

TRANSIT = """You review a walk still in progress. Images are chronological first-person views. 'start' is the last review frame, 'end' is now. F is a forward attempt, L/R rotate the camera. Earlier notes may be wrong.
First describe only what the latest views SHOW changed during this interval (fact, under 12 words), with a displayed evidence frame ID. Do not copy the plan or the last note.
Has the walk actually diverged from the instruction so far? Give a cause only with positive visual evidence:
wrong = entered the wrong passage, missed a required turn, or is continuing on a conflicting branch;
back = returned along the route against the instruction;
past = moved away after passing the required stopping place;
stuck = repeated attempts with no visible progress.
Use none when on course OR uncertain. Approaching, not yet seeing a later landmark, turning to look, or not having finished cannot by itself show divergence. Check for a corrected course.
Record new choices or resolve a prior junction in forks. If there are multiple real openings, give the frame at, short exits (direction and landmark), one-based choice actually taken, and the later frame via showing it. If unresolved, choice=via=0. If no junction use [].
On first review, cuts lists the last word numbers for successive instruction goals through the final word. Keep goals fixed thereafter. proof is the cumulative list of frame IDs, one per completed leading goal. Keep prior support unless contradicted, shorten if mistaken. A visible exit is not a crossed doorway. Leave stopping pending while moving. Cite only displayed frames for new evidence."""

def schema(first):
    t=structured.SCHEMA['properties']
    fields=['forks']+(['cuts'] if first else [])+['proof']
    return structured.obj(fact=t['fact'],evidence=t['evidence'],
        cause={'enum':['none','wrong','back','past','stuck']},**{k:t[k] for k in fields})

def session(port,folder,log,prompt=TRANSIT):
    q=[structured_replay.qwen(port,folder,log,system=prompt,schema=schema(i)) for i in (False,True)]
    return lambda ids,data:q['words' in data](ids,data)

def monitor(memory,actions,ask,stop,initial,*,read=True,global_views=False):
    if memory['temporal']:
        raise ValueError('Start fresh on each recording')
    for start,end,terminal in simple.checkpoints(actions):
        if terminal and memory['temporal']:
            yield arrival.terminal(memory,actions,start,end,stop,'M16')
            continue
        ids,data=structured.review_input(memory,actions,start,end,terminal,read=read)
        if global_views:
            ids=simple.route_views(actions,end)
        if terminal:
            answer=initial(ids,data)
        else:
            answer=ask(ids,data)
            answer=dict(answer,verdict='ok' if answer['cause']=='none' else 'off')
        step=structured.update(memory,ids,data,answer,actions[:end])
        if terminal:
            memory['progress']['arrival']=dict(frame=end,verdict=step['verdict'],views=ids)
        else:
            step['cause']=answer['cause']
        yield step
