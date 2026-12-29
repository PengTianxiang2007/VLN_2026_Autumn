"""M37 asks for a positive reason to reject the proposed location."""
from core.evo_recovery import structured
from endpoint_exp import approach

REJECT="""A walker has proposed STOP. The first-person views run from the beginning to the current position and show the final approach. Use the original ordered directions to identify the particular stopping place. A camera turn can hide a nearby landmark. Allow a few steps of error and a corrected detour. Look for positive evidence that continuing or returning is still necessary: the target lies beyond a required passage, the walker ended on another branch or floor, or moved away from the stopping area. Is this a misplaced STOP? Yes means it is misplaced. No means it is acceptable or the evidence is ambiguous. Answer Yes or No only."""

def terminal(memory,actions,start,end,ask):
    p=memory['progress']
    ids=approach(actions,start,end)
    margin=ask(p['instruction'],ids,REJECT,f'Proposed STOP at frame {end}.')
    verdict='off' if margin<0 else 'ok'
    observation=p['observation']
    data=dict(start=start,end=end,proposed_stop=True,executed=''.join('SFLR'[a] for a in actions[start:end]))
    ans=dict(proof=p['proof'],forks=[],fact='',evidence=end,verdict=verdict)
    row=structured.update(memory,ids,data,ans,actions[:end])
    row['margin']=-margin
    p['observation']=observation
    p['arrival']=dict(frame=end,verdict=verdict,views=ids)
    return row
