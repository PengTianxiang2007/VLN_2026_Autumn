"""Development-only ablations for the endpoint. No additional question at runtime."""
from itertools import groupby
from core.evo_recovery import simple,structured,structured_replay

CHECK = """An indoor navigation expert proposes to STOP now. Judge the final location, not merely the sequence of turns. Use the original instruction, earlier references and the actual approach to distinguish similar rooms, doorways and objects. Prior notes may be wrong. F is a forward attempt and L/R turn the camera, which may end facing away from the goal.
Describe the location actually visible at the end in under 12 words and cite one shown frame. Is the current camera within a few walking steps of the requested stopping position? A nearby spot counts despite imperfect alignment or a corrected detour. Use:
near if there or plausibly close,
short if a required passage or substantial walk still lies ahead,
wrong if the approach establishes a different room, branch or landmark instance,
past if the agent moved away from the correct area,
unknown if the evidence cannot resolve this.
Do not assume an object in the distance is already reached. Do not reject a stop just because a landmark has left the camera's field of view."""
END=structured.obj(fact=structured.TEXT,evidence=structured.INT,
                   location={'enum':['near','short','wrong','past','unknown']})

def between(actions,ids):
    def compress(chunk):
        return ' '.join(str(len(list(group)))+'SFLR'[a] for a,group in groupby(chunk))
    path='\n'.join(f'{a} to {b}: '+compress(actions[a:b]) for a,b in zip(ids,ids[1:]))
    return 'Executed commands between views (F=forward attempt, L/R=turn):\n'+path

def terminal(m,actions,start,end,port,folder,log,judge,v):
    p=m['progress']
    ids,data=structured.review_input(m,actions,start,end,True)
    if v=='M28':
        ask=structured_replay.qwen(port,folder,log,system=CHECK,schema=END)
        x=ask(ids,data)
        assessment={'near':'ok','unknown':'unclear'}.get(x['location'],'off')
        ans=dict(x,proof=p['proof'],forks=[],verdict=assessment)
        step=structured.update(m,ids,data,ans,actions[:end])
        step['location']=x['location']
    else:
        ctx=f'Proposed STOP at frame {end}.'
        if v=='M27':
            ids=simple.route_views(actions,end)
            ctx+='\n'+between(actions,ids)
        elif v!='M26':raise ValueError(v)
        margin=judge(p['instruction'],ids,simple.WHOLE,ctx)
        prev=p['observation']
        verdict='off' if margin>simple.STOP_MARGIN else ('ok' if margin<0 else 'unclear')
        ans=dict(proof=p['proof'],forks=[],fact='',evidence=end,verdict=verdict)
        step=structured.update(m,ids,data,ans,actions[:end])
        step['margin']=margin
        p['observation']=prev
    p['arrival']=dict(frame=end,verdict=step['verdict'],views=ids)
    return step
