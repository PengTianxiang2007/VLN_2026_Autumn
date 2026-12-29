"""Small reversible policy memory updated only from paired development episodes."""
from copy import deepcopy

ARMS=('A','C','T','K')
DEFAULT={'route:local':'C','route:return':'K','stop:local':'C','stop:return':'T'}


def choose(context,available,memory):
    base=DEFAULT[context]
    action=memory.get(context,{}).get('promote',base)
    return action if action in available else base


def update(previous,pairs,*,feedback=True):
    new=deepcopy(previous)
    for context,outcomes in pairs:
        g=DEFAULT[context]
        base=outcomes[g]
        cell=new.setdefault(context,{'pairs':{}})
        for name,x in outcomes.items():
            if name==g:continue
            if name not in ARMS:raise ValueError('Unknown comparison arm')
            r=cell['pairs'].setdefault(name,dict(n=0,win=0,loss=0,passed=0,moves=0))
            r['n']+=1
            r['win']+=int(x['success']>base['success'])
            r['loss']+=int(x['success']<base['success'])
            if feedback:
                r['passed']+=int(x['local']=='expert')-int(base['local']=='expert')
            r['moves']+=x['moves']-base['moves']
    for state in new.values():
        state.pop('promote',None)
        ranks=[]
        for name,r in state['pairs'].items():
            n=r['n']
            gain=r['win']-r['loss']
            if n>=3 and (gain>0 or (gain==0 and r['passed']>=2)):
                ranks.append((gain/n,r['passed']/n,-r['moves']/n,-ARMS.index(name),name))
        if ranks:state['promote']=max(ranks)[-1]
    return new


def feedback_record(s):
    """Deliberately omit trial IDs, instructions, frames, paths, SPL and distance."""
    fields=('success','local','moves')
    return s['context'],{k:{field:o[field] for field in fields} for k,o in s['outcomes'].items()}


def best_fixed(records):
    def fixed(arm):
        def pick(s):
            trials=s['outcomes']
            return trials.get(arm,trials.get('C',trials['A']))
        outcomes=[pick(s) for s in records]
        return sum(o['success'] for o in outcomes),-sum(o['moves'] for o in outcomes),-ARMS.index(arm)
    return max(ARMS,key=fixed)
