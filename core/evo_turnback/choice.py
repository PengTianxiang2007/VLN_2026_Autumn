"""Learn only how to hand back a command after the external controller has already moved."""

COLD='original'
WARM='history'


def sector(actions):
    """Camera rotation since the final external forward, independent of pose sensors."""
    turns=0
    for act in reversed(actions):
        if act=='F':
            error=abs((turns+12)%24-12)*15
            return ('straight' if error<=45 else 'turned'),error
        if act not in 'LR':raise ValueError('Illegal correction')
        turns+=1 if act=='R' else -1
    raise ValueError('No forward approach')


def empty():
    return {s:{a:[0,0] for a in (COLD,WARM)} for s in ('straight','turned')}


def prefer(cell):
    (x,n),(y,m)=[cell[a] for a in (COLD,WARM)]
    if min(n,m)>=2 and (y+1)*(n+2)>(x+1)*(m+2):return WARM
    return COLD


def pooled(bank):
    return {a:[sum(c[a][j] for c in bank.values()) for j in (0,1)] for a in (COLD,WARM)}


def update(bank,revealed):
    for context,arm,success in revealed:
        assert context in bank and arm in (COLD,WARM) and success in (0,1)
        cell=bank[context][arm]
        cell[0]+=int(success)
        cell[1]+=1
