"""Cross-episode evidence. Only small, anonymous, paired counts survive an update."""
from copy import deepcopy

ARMS=('A','C','E')
CONTEXTS=('stop:match','stop:mismatch','route:match','route:mismatch')


def choose(context, available, memory):
    if context not in CONTEXTS or not {'A','C'}<=set(available):
        raise ValueError('Invalid reentry decision')
    default='C' if context.endswith(':match') or 'E' not in available else 'E'
    action=memory.get(context,{}).get('promote',default)
    return action if action in available else default


def update(previous,experiences):
    """Challenge the unadapted policy on shared opportunities, never compare unrelated alerts."""
    memory=deepcopy(previous)
    for context, outcomes in experiences:
        default=choose(context,outcomes,{})
        cell=memory.setdefault(context,{'pairs':{}})
        ref=outcomes[default]
        for arm, obs in outcomes.items():
            if arm==default: continue
            if arm not in ARMS: raise ValueError('Invalid arm')
            key=default+'>'+arm
            state=cell['pairs'].setdefault(key,dict(n=0,win=0,loss=0,progress=0,moves=0))
            state['n']+=1
            state['win']+=int(obs['success']>ref['success'])
            state['loss']+=int(obs['success']<ref['success'])
            state['progress']+=int(obs['local']=='expert')-int(ref['local']=='expert')
            state['moves']+=obs['moves']-ref['moves']
    for cell in memory.values():
        cell.pop('promote',None)
        candidates=[]
        for key,s in cell['pairs'].items():
            gain=s['win']-s['loss']
            n=s['n']
            if n>=3 and (gain>0 or (gain==0 and s['progress']>=2)):
                arm=key[-1]
                candidates.append((gain/n,s['progress']/n,-s['moves']/n,-ARMS.index(arm),arm))
        if candidates:
            cell['promote']=max(candidates)[-1]
    return memory
