"""A bounded comparison between an earlier landmark approach and the current place."""
from bridge import OUT,ROOT,sources,cohort
from supported import apply,PANEL
from core.evo_recovery.relations import compress_actions
import hashlib,json


GOAL="""Locate the end of a partial indoor walk. Front views are shown in time order, with gaps. Only the last view is current. Some frames can show a similar object at the wrong place. Check which occurrence the agent approached, the room entered or passed and what branch it followed. Use physical travel, not camera turns, to assess displacement. The desired landmark could be just behind the camera. If it was seen earlier, decide whether the current place is still nearby. If not yet reached, consider the remaining walk through actual openings. The recording may end anywhere. Is the camera CURRENTLY within about three metres walking distance of the specified final location? Reply only Yes or No."""

ROUTE="""Check a partial indoor walk in progress. The last image is the CURRENT front view. Evaluate the last actual path change against the instruction in order. A turn to look around, temporary occlusion or uncompleted later step can be compatible. Compare repeated landmarks using the entrance and the preceding approach. Check whether the camera travelled into a different branch, passed a required turn, continued well past the destination, or already came back. A candidate reference view supplied by a retrieval model might show a similar object elsewhere. Is the CURRENT position still compatible with progress along the intended route? Reply only Yes or No."""


class Gate:
    def __init__(self):
        self.n=0
        self.last=None
        self.distance=0
        self.closed=False

    def due(self,r,expert):
        if self.closed:return False
        self.closed=bool(r['stalled'] or r['stop'])
        if r['stalled']:return False
        p=apply(r,expert,PANEL['M13'])
        if r['stop']:
            return bool(p['alarm'] or r['b'] or r['position'] in ('outside','wrong_place')
                        or r['landmarks']['departed'] or r['seg'] or r['g']>=0)
        self.distance+=r['advanced']
        if self.n>=2:
            if p['alarm']:self.closed=True
            return False
        if not (p['alarm'] or (r['b'] and (r['landmarks']['departed'] or
            r['info']['confirmed_revisit'] or (r['seg']>=2 and r['state']=='disputed'
            and r['advanced']>=2 and r['info']['conflict_travel']>=5)))):return False
        if self.last is not None and self.distance<5 and not p['alarm']:return False
        self.last=r['t']
        self.n+=1
        self.distance=0
        return True


def views(r,frames,actions):
    t=r['t']
    if t!=len(actions) or len(frames)!=t+1:raise ValueError('out of prefix')
    z=r['landmarks']
    q=r['info']
    picks=[]
    def add(*times):
        for j in times:
            if j is not None and j not in picks and 0<=j<=t and len(picks)<8:picks.append(j)
    add(t)
    if q['revisit_pair']:add(*q['revisit_pair'])
    reference=z['target'] if r['stop'] else z['active']
    if reference:add(reference['peak'])
    if z['turns']:
        latest=z['turns'][-1]
        add(latest['start'],latest['end'],latest['confirmed_at'])
    # Surround the visual match by actual forward motion in both directions.
    travel=[v['frame'] for v in frames if v['motion']=='advanced']
    if reference:
        j=reference['peak']
        before=[f for f in travel if f<j]
        after=[f for f in travel if f>j]
        if len(after)>=4:add(after[3])
        if len(before)>=4:add(before[-4])
    if q['first_conflict'] is not None:add(q['first_conflict'])
    if q['anchor']:add(q['anchor'])
    if len(travel)>=5:add(travel[-5])
    if z['active']:add(z['active']['peak'])
    if z['target']:add(z['target']['peak'])
    add(0,*q['frames'])
    while len(picks)<min(8,t+1):
        add(max((i for i in range(t+1) if i not in picks),key=lambda i:min(abs(i-f) for f in picks)))
    return sorted(picks)


def question(r,instruction,frames,actions,arm):
    if arm not in ('timeline','even'):raise ValueError(arm)
    ids=views(r,frames,actions)
    t=r['t']
    if arm=='even' and len(ids)>1:ids=[round(t*i/(len(ids)-1)) for i in range(len(ids))]
    z=r['landmarks']
    context=['Frame log. F means attempted forward, L and R are turn commands. '
             'The visual motion count is approximate, not metres.']
    prior=0
    for j in ids:
        traveled=sum(x['motion']=='advanced' for x in frames[prior+1:j+1])
        log=compress_actions(actions[prior:j]) or 'initial view'
        entry=f'{j}: {log}, observed advances {traveled}'
        if arm=='timeline':
            labels=list(dict.fromkeys(x['label'] for x in (z['active'],z['target'])
                                      if x and not x['weak'] and x['peak']==j))
            if labels:entry+='; possible visual match only: '+', '.join(labels)
        context.append(entry)
        prior=j
    prompt=GOAL if r['stop'] else ROUTE
    body='\n'.join(context)
    digest=hashlib.sha256(json.dumps([instruction,prompt,body,ids]).encode()).hexdigest()
    return dict(t=t,ids=ids,context=body,prompt=prompt,digest=digest,job='landmark' if r['stop'] else 'branch')
