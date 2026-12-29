"""Learn to reattach history with one observation per trial and no paired labels."""
from copy import deepcopy

CONTEXTS=('stay','return')
MODES=('cold','warm')


def empty():
    return {k:{v:[0,0] for v in MODES} for k in CONTEXTS}


def opportunities(available):
    if 'H' in available:
        assert 'P' in available
        return 'return',('P','H')
    if 'W' in available:
        assert 'C' in available
        return 'stay',('C','W')
    return None,('C','C') if 'C' in available else ('A','A')


def restore(bank,place):
    if place is None:return False
    (x,n),(y,m)=[bank[place][a] for a in MODES]
    return min(n,m)>=2 and (y+1)*(n+2)>(x+1)*(m+2)


def act(bank,available,*,stage=2,index=0):
    place,labels=opportunities(available)
    if stage==0:warm=index%2==1
    elif stage==1:warm=restore(bank,place)^(index%3==2)
    elif stage==2:warm=restore(bank,place)
    else:raise ValueError('Invalid experience block')
    return labels[int(warm)]


def update(bank,observations):
    """Input triples are (place, chosen_mode, one binary result or unknown)."""
    out=deepcopy(bank)
    for place,chosen,observed in observations:
        assert place in CONTEXTS and chosen in MODES and observed in (0,1,None)
        if observed is not None:
            counts=out[place][chosen]
            counts[0]+=observed
            counts[1]+=1
    return out
