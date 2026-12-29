"""Learn a single angular exclusion threshold from the continuation that actually ran."""
import math
from .revisit import observed

GRID=tuple(range(0,181,15))
EPS=1e-9


def empty():
    return [0]*(len(GRID)-1)


def threshold(scores):
    if len(scores)!=12:raise ValueError('Expected twelve angular margins.')
    return GRID[max(range(13),key=([0]+list(scores)).__getitem__)]


def bearing(seq):
    r=observed(seq,'')
    d=math.hypot(r.x,r.z)
    if d<1.5-EPS:return None
    theta=r.yaw*math.pi/12
    f=-r.x*math.sin(theta)-r.z*math.cos(theta)
    b=r.x*math.cos(theta)-r.z*math.sin(theta)
    return math.degrees(math.atan2(abs(b),f))


def stop_turn(whole,angle):
    """Keep as much of the old alignment as is consistent with the learned constraint."""
    assert angle in GRID and 'F' in whole and set(whole)<=set('LRF')
    best,largest=whole,-1.
    for n in range(len(whole),whole.rindex('F'),-1):
        seq=whole[:n]
        a=bearing(seq)
        if a is None or a+EPS>=angle:return seq
        if a>largest+EPS:best,largest=seq,a
    return best


def experience(correction,after):
    local=observed(correction,after[:32])
    return bearing(correction),local.label()


def update(scores,rows):
    """Each score counts corrected classification errors versus never predicting a return."""
    out=list(scores)
    for angle,event in rows:
        if event=='unknown':continue
        assert angle is not None and 0<=angle<=180 and event in ('away','revisit')
        sign=1 if event=='revisit' else -1
        for i,d in enumerate(GRID[1:]):
            if angle+EPS<d:out[i]+=sign
    return out
