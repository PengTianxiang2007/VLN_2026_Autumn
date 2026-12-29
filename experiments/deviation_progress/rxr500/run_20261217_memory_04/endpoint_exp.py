"""Single STOP call. Compare the stopping area from the actual approach."""
from core.evo_recovery import simple,structured

PLACE = """Judge an indoor navigation STOP. The images follow one continuous walk from the start to the proposed stop. Use the instruction to identify the intended stopping place. Use the approach to tell similar doors, rooms and objects apart. Decide where the camera is standing in the last image. A destination still down the passage, beyond a turn or left behind is a miss. A correct stop can face away from the landmark. Allow a few steps of error and ignore detours that have been corrected. Is the camera now at the intended stopping place? Answer Yes or No only."""

def approach(actions,start,end):
    whole=simple.route_views(actions,end)
    prefix=simple.route_views(actions,start)
    recent=[start+round((end-start)*i/3) for i in range(4)]
    ids=set(prefix[::2]) | set(recent)
    for i in reversed(whole):
        if len(ids)>=8:break
        ids.add(i)
    return sorted(ids)

def terminal(memory,actions,start,end,ask,version):
    p=memory['progress']
    ids=approach(actions,start,end) if version in ('M22','M23') else simple.route_views(actions,end)
    question=PLACE if version in ('M21','M23') else simple.WHOLE
    margin=ask(p['instruction'],ids,question,f'Proposed STOP at frame {end}.')
    data=dict(start=start,end=end,proposed_stop=True,executed=''.join('SFLR'[a] for a in actions[start:end]))
    verdict='off' if margin>simple.STOP_MARGIN else ('ok' if margin<0 else 'unclear')
    prev=p['observation']
    x=dict(proof=p['proof'],forks=[],evidence=end,fact='',verdict=verdict)
    row=structured.update(memory,ids,data,x,actions[:end])
    row['margin']=margin
    p['observation']=prev
    p['arrival']=dict(frame=end,verdict=verdict,views=ids)
    return row
