"""M32 preserves the approach and includes evidence from earlier in the same walk."""
from core.evo_recovery import simple,structured
from endpoint_exp import approach

def evidence_views(memory,actions,start,end):
    ids={0,*(start+round((end-start)*i/3) for i in range(4))}
    ids.update(memory['progress']['proof'][-1:])
    if memory['spatial']:
        f=memory['spatial'][-1]
        ids.add(f['at'])
        if f['choice']:ids.add(f['via'])
    for i in approach(actions,start,end):
        if len(ids)>=8:break
        ids.add(i)
    return sorted(ids)

def terminal(memory,actions,start,end,judge,*,anchors=True,selector=None):
    if selector:
        ids=selector(memory,actions,start,end)
    else:
        ids=evidence_views(memory,actions,start,end) if anchors else approach(actions,start,end)
    p=memory['progress']
    margin=judge(p['instruction'],ids,simple.WHOLE,f'Proposed STOP at frame {end}.')
    verdict='off' if margin>simple.STOP_MARGIN else ('ok' if margin<0 else 'unclear')
    prev=p['observation']
    data=dict(start=start,end=end,proposed_stop=True,executed=''.join('SFLR'[a] for a in actions[start:end]))
    row=structured.update(memory,ids,data,dict(proof=p['proof'],forks=[],evidence=end,fact='',verdict=verdict),actions[:end])
    row['margin']=margin
    p['observation']=prev
    p['arrival']=dict(frame=end,verdict=verdict,views=ids)
    return row
