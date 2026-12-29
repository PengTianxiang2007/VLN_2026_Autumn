"""Stop or restart. Counts are learned from a single observed terminal per contested STOP."""
from hashlib import sha256

CONTEXTS=('current','queued')
OPTIONS=('stop','continue')


def empty():
    return {c:{a:[0,0] for a in OPTIONS} for c in CONTEXTS}


def best(cell):
    x,n=cell['stop']
    y,m=cell['continue']
    return 'continue' if min(m,n)>=2 and (y+1)*(n+2)>(x+1)*(m+2) else 'stop'


def decisions(bank):
    return {c:best(bank[c]) for c in CONTEXTS}


def pooled(bank):
    return best({a:[sum(bank[c][a][i] for c in CONTEXTS) for i in (0,1)] for a in OPTIONS})


def explore(block,scene,eid):
    assert block in range(4)
    x=int.from_bytes(sha256(f'evonav-stop-check-v1/{scene}/{eid}'.encode()).digest(),'big')
    return x%2==1 if block==0 else x%3==0


def decide(bank,context,disagree,flip=False):
    if not disagree:return 'stop'
    choice=best(bank[context])
    return OPTIONS[1-OPTIONS.index(choice)] if flip else choice


def update(bank,received):
    result={c:{a:list(bank[c][a]) for a in OPTIONS} for c in CONTEXTS}
    for item in received:
        if set(item)!={'context','choice','success'} or type(item['success'])!=int or item['success'] not in (0,1):
            raise ValueError('Expected one observed binary outcome')
        counts=result[item['context']][item['choice']]
        counts[0]+=item['success']
        counts[1]+=1
    return result


def feedback(lock,success):
    if not lock['disagree']:return None
    return dict(context=lock['context'],choice=lock['choice'],success=success)
