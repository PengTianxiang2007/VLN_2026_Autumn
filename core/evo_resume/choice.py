"""Two contexts, anonymous paired counts, and a reversible choice against clear-in-place."""
from copy import deepcopy

ARMS=('A','D','P','H')
DEFAULT='D'


def choose(bank,context,available):
    arm=bank.get(context,{}).get('chosen',DEFAULT)
    return arm if arm in available else DEFAULT


def evidence(s):
    return s['context'],{k:(v['success'],v['feedback'],v['moves']) for k,v in s['outcomes'].items()}


def update(old,batch,mode='both'):
    assert mode in ('both','terminal','local')
    out=deepcopy(old)
    for context,values in batch:
        assert context in ('same','changed') and DEFAULT in values
        cell=out.setdefault(context,{'pairs':{}})
        b,l,m=values[DEFAULT]
        for a,(success,local,moves) in values.items():
            if a==DEFAULT:continue
            assert a in ARMS
            r=cell['pairs'].setdefault(a,dict(n=0,net=0,judged=0,steady=0,moves=0))
            r['n']+=1
            if mode!='local':r['net']+=success-b
            if mode!='terminal' and 'unknown' not in (local,l):
                r['judged']+=1
                r['steady']+=int(local=='steady')-int(l=='steady')
            r['moves']+=moves-m
    for cell in out.values():
        cell.pop('chosen',None)
        ranked=[]
        for a,r in cell['pairs'].items():
            n=r['n']
            if n>=4 and (r['net']>0 or (r['net']==0 and r['steady']>=2)):
                ranked.append((r['net']/n,r['steady']/n,-r['moves']/n,-ARMS.index(a),a))
        if ranked:cell['chosen']=max(ranked)[-1]
    return out


def fixed(batch):
    batch=list(batch)
    def rank(arm):
        data=[v.get(arm,v[DEFAULT]) for _,v in batch]
        return (sum(r[0] for r in data),-sum(r[2] for r in data),-ARMS.index(arm))
    return max(ARMS,key=rank)


def feedback(scores,translated,tau):
    if len(scores)<3:return 'unknown'
    if any(sum(scores[i-3:i])/3>tau for i in range(3,len(scores)+1)):return 'relapse'
    return 'steady' if translated else 'unknown'
