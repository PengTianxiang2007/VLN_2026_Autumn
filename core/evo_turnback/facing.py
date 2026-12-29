"""Anonymous direction risk from executed actions. No timestamps, poses or reward required."""
import math
from .revisit import observed


def sector(moves):
    r=observed(moves,'')
    distance=math.hypot(r.x,r.z)
    if distance<1.5-1e-9:return None
    theta=r.yaw*math.pi/12
    cosine=-(r.x*math.sin(theta)+r.z*math.cos(theta))/distance
    return 'toward' if cosine>1e-9 else 'away'


def options(rewind):
    assert 'F' in rewind and set(rewind)<=set('LRF')
    return dict(H=rewind,V=rewind.rstrip('LR'))


def empty():
    return dict(toward=[0,0],away=[0,0])


def record(bank,direction,event):
    if direction is None or event=='unknown':return
    assert event in ('away','revisit')
    counts=bank[direction]
    counts[0]+=1
    counts[1]+=int(event=='revisit')


def learn(bank,correction,following):
    track=observed(correction,following[:32])
    event=track.label()
    record(bank,sector(correction),event)
    return event


def lower(first,second):
    n0,v0=first
    n1,v1=second
    return min(n0,n1)>=2 and (v1+1)*(n0+2)<(v0+1)*(n1+2)


def choose(bank,rewind):
    a,b=[sector(seq) for seq in options(rewind).values()]
    if a is None or b is None or a==b:return 'H'
    return 'V' if lower(bank[a],bank[b]) else 'H'
