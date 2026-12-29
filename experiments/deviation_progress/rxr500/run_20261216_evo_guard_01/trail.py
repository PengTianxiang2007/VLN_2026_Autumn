"""Prefix evidence for actual travel, scored before seeing a STOP proposal."""
from probe import spread,approach
from inputs import windows
TRACK="""You monitor an indoor robot partway through a real route. Ordered first-person images begin at the start and show progress up to now. Only the beginning of the instruction needs to have been completed. Check the sequence of rooms, turns, entrances and landmark instances actually traversed. Temporary camera turns and not seeing a future target are normal. Based on visible transitions, is the path so far consistent with a correct prefix of the instruction? Answer Yes or No only."""
BREAK="""These front views are samples from the start of a walk through the CURRENT frame. The robot can still be partway along the route. Check for a concrete missed turn after the correct landmark, an incompatible room, reversal, loop, or walking past the required destination. Mere absence of a future object, a temporary look around or pending instructions do not count. Does visible motion establish that the robot has actually gone off route? Answer Yes or No only."""
ARRIVAL="""A robot is following navigation instructions. These ordered views show only the most recent part of its journey. It may be far from its goal. Is the last image taken close to the intended final stopping location given the landmark instance, layout and approach, within roughly three metres? Reply Yes or No only."""

def pivot(a,t):
    # Retrieval keeps coverage and recent changes of heading after forward travel.
    ids={0,t}
    turns=[]
    j=0
    for i,x in enumerate(a):
        if x!=1:continue
        if i-j>=2 and j>0:turns.append((j,i))
        j=i+1
    for before,after in turns[-2:]:
        ids.update([before,after])
    candidates=set(spread(a,t))-ids
    while len(ids)<8 and candidates:
        k=max(candidates,key=lambda i:(min(abs(i-j) for j in ids),i))
        ids.add(k)
        candidates.remove(k)
    return sorted(ids)

def observe(c,r):
    previous=0
    evidence=[]
    for s,t,stop in windows(c['actions']):
        if stop:break
        a=c['actions'][:t]
        if a[previous:].count(1)<8 and t-previous<18:continue
        context='Current frame '+str(t)+'. No stop has been proposed.'
        score=r.ask(c,spread(a,t),t,'track',TRACK,context)
        cross=None
        if score>=-2 or (evidence and evidence[-1]['track']>=0):
            cross=-r.ask(c,pivot(a,t),t,'exit',BREAK,context)
        evidence.append(dict(t=t,track=score,cross=cross))
        previous=t
    return evidence
