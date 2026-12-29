"""The bank stores paired outcomes only. No routes, RGB, snippets or model weights."""
from copy import deepcopy

ARMS=('A','C','W','P','H')
DEFAULT='C'


def choose(bank,context,available):
    if bank.get('protocol')=='single':
        from .single import act
        return act(bank['counts'],available,stage=bank.get('stage',2),index=bank.get('index',0))
    arm=bank.get(context,{}).get('chosen',DEFAULT)
    return arm if arm in available else DEFAULT


def evidence(s):
    return s['context'],{k:(v['success'],v['feedback'],v['moves']) for k,v in s['outcomes'].items() if k in ARMS}


def update(old,batch,mode='both'):
    assert mode in ('both','terminal','local')
    out=deepcopy(old)
    for context,values in batch:
        assert context in ('cut','full') and DEFAULT in values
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
                r['steady']+=int(local=='progress')-int(l=='progress')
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
