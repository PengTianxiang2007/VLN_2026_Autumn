"""Episode-local landmark candidates from unmodified English instructions.

Phrase matching only nominates observations for inspection. It must never award
an ordinal, a passage or completion, or claim two sightings are one object.
"""
import re
import numpy as np
from .spatial import clauses


# Keep compound nouns, attributes and room names. Split action and reference
# phrases, avoiding a separate object per adjective or navigation preposition.
BOUNDARIES=set(('a an the at by of and in on off along via as its your my their our our toward towards with '
    'from to into onto for out until under underneath above before after beside across over through down '
    'around around up behind nearest near past between next alongside across close which that this there '
    'these those continue following follow if you yourself i we he she face facing starting start now should '
    'can have has take turn turns turning make makes look looks go going goes went find come coming head '
    'see seeing saw reach reaching keep stop wait stand pause enter exit leave leaving walk pass passing '
    'move proceed cross veer bear bend steps step straight slightly directly ahead forward forwards back '
    'backwards return end front side just then once where when do not while it they again will till be get '
    'is are was were down left right first second third fourth last final another other same more few way '
    'immediately further where halfway far enough here next so all rightmost leftmost against one two three '
    'four five six some little rightward leftward put stay remain outside inside open opening away middle '
    'center rightwards leftwards downwards upwards facing about several very well still beyond').split())
EMPTY=set(('room rooms place area space section corner path position point direction entrance turn opening '
           'threshold set pair threshold building floor ground spot step example view middle bottom '
           'top way finish house gap either each many large small narrow short tall long wide next '
           'first second third end bit again small time point them meet around start walking moving '
           'must continue enough opposite could called right left towards into across').split())
VAGUE=set('door doors doorway doorways hall hallway corridor area room rooms floor wall passage'.split())
ORDINAL=re.compile(r'\b(first|second|third|fourth|last|next|\d+(?:st|nd|rd|th))\b',re.I)
NEGATE=re.compile(r"\b(not|never|avoid|skip|ignore|do not|don.t)\b",re.I)
STOP=re.compile(r'\b(stop|wait|halt|stand|remain|pause)\b',re.I)


def phrases(text):
    """Propose landmarks and keep each occurrence tied to its source clause."""
    parts=clauses(text)
    results=[]
    for c in parts:
        span=c['span']
        tokens=list(re.finditer(r"[a-zA-Z0-9]+(?:[-'][a-zA-Z]+)*|[.,;:!?]",span))
        group=[]
        for t in tokens+[None]:
            if t and t[0].lower() not in BOUNDARIES and t[0][0].isalpha():
                group.append(t)
                continue
            if group:
                start=group[0].start()
                end=group[-1].end()
                piece=span[start:end]
                words=[x[0].lower().replace('-',' ') for x in group]
                label=' '.join(words)
                group=[]
                if len(words)>6 or all(v in EMPTY or len(v)<2 for v in words):continue
                before=span[:start]
                tail=before.split(',')[-1]
                if NEGATE.search(tail):continue
                results.append(dict(label=label,clause=c['id'],span=piece,offset=[start,end],
                            ordinal=bool(ORDINAL.search(' '.join(tail.split()[-4:]))),
                            vague=label in VAGUE,at_stop=bool(STOP.search(before))))
    if not results:return []
    direct=[x for x in results if x['at_stop']]
    # A repeated goal word is a reference to check, never an identity match.
    last=(direct or results)[-1]['clause']
    for i,r in enumerate(results):
        r['mention']=i
        r['goal']=r['clause']==last and (r['at_stop'] or not direct)
        r['repeated']=sum(x['label']==r['label'] for x in results)>1
    return results


def prompts(text):
    return list(dict.fromkeys(x['label'] for x in phrases(text)))


def descriptions(label):
    return ['a photo of '+label,'a photo of the '+label+' in a home',
            'indoor view showing '+label]


def turns(frames):
    """Committed relative turns with visual rotation and subsequent travel.

    Adjacent corrective turns in the same place are combined. No position,
    distance or heading in a global reference frame is integrated.
    """
    group=None
    events=[]
    for r in frames:
        t=r['frame']
        if r['executed'] in ('left','right'):
            if group is None:
                group=dict(start=t-1,end=t,net=0,observed=0,forward=0)
            group['net']+=1 if r['executed']=='left' else -1
            group['observed']+=int(r['motion']=='rotation')
            group['end']=t
            group['forward']=0
        elif group and r['motion']=='advanced':
            group['forward']+=1
            if group['forward']>=2:
                if abs(group['net'])>=2 and group['observed']:
                    events.append(dict(**group,confirmed_at=t,side='left' if group['net']>0 else 'right'))
                group=None
    return events


class LandmarkMemory:
    """Read a strictly increasing series of observations from a NavigationBank."""
    def __init__(self,text,labels,vectors,scale,bias):
        self.mentions=phrases(text)
        self.labels=prompts(text)
        if list(labels)!=self.labels:raise ValueError('wrong text descriptors')
        matrix=np.asarray(vectors,dtype=np.float32)
        if matrix.ndim!=3 or len(matrix)!=len(self.labels) or not np.isfinite(matrix).all():
            raise ValueError('bad text descriptors')
        self.matrix=matrix.mean(axis=1)
        self.scale=float(scale)
        self.bias=float(bias)
        self.ids={label:i for i,label in enumerate(self.labels)}
        self.readings=[]
        self.latest=None

    def observe(self,visit,descriptor):
        t=visit['frame']
        if (self.readings and t<=self.readings[-1]['frame']) or (not self.readings and t):
            raise ValueError('invalid view order')
        if visit['visit_id']!=len(self.readings):raise ValueError('skipped observation')
        scores=self.matrix@np.asarray(descriptor,np.float32)*self.scale+self.bias
        if not np.isfinite(scores).all():raise ValueError('non-finite score')
        self.readings.append(dict(frame=t,view=visit['visit_id'],place=visit['place_id'],
                             advanced=visit['advanced'],scores=[round(float(v),3) for v in scores]))

    def _reference(self,name):
        i=self.ids[name]
        def score(x):return x['scores'][i]
        here=self.readings[-1]
        last=here['advanced']
        best=max(self.readings,key=lambda x:(score(x),x['frame']))
        recent=max((x for x in self.readings if last-x['advanced']<=4),
                   key=lambda x:(score(x),x['frame']))
        # Distinct approach observations supporting one local sighting. A
        # turn on the spot cannot increase the count of supporting places.
        support=[x for x in self.readings if abs(x['advanced']-best['advanced'])<=6
                 and score(x)>=max(-4.,score(best)-2.5)]
        confirmed=len({x['place'] for x in support})>=2
        steps=last-best['advanced']
        rise=round(score(best)-score(self.readings[0]),3)
        decline=round(score(best)-score(recent),3)
        weak=score(best)<-3
        return dict(label=name,peak=best['frame'],peak_view=best['view'],peak_place=best['place'],
                    best=score(best),current=score(here),recent=score(recent),recent_frame=recent['frame'],
                    advanced_after=steps,approach_gain=rise,drop=decline,weak=weak,
                    nearby=bool(not weak and steps<=5 and rise>=3),
                    gone=bool(not weak and steps>=10 and decline>=3 and best['place']!=here['place']),
                    multi_place=confirmed,support=[x['frame'] for x in support])

    def update(self,row,frames):
        t=row['t']
        if t!=len(frames)-1 or self.readings[-1]['frame']!=t:
            raise ValueError('unaligned window')
        if self.latest and self.latest['t']>=t:raise ValueError('window already processed')
        # Only rank matching views over the prefix seen so far.
        refs={name:self._reference(name) for name in self.labels}
        goals=[x for x in self.mentions if x['goal']]
        active=[x for x in self.mentions if x['clause']==row['active']]
        def pick(items):
            if not items:return None
            def merit(x):
                z=refs[x['label']]
                return z['best']-int(x['vague'])+int(z['multi_place']),z['peak']
            item=max(items,key=merit)
            return dict(**refs[item['label']],mention=item['mention'],clause=item['clause'],
                        ambiguous=item['repeated'] or item['ordinal'] or item['vague'])
        goal=pick(goals)
        focus=pick(active)
        approach=False
        departed=False
        if goal and not goal['ambiguous']:
            approach=bool(goal['nearby'] and goal['multi_place'])
            departed=bool(goal['gone'] and goal['multi_place'] and not row['allow_return'] and
                          not any(refs[x['label']]['nearby'] for x in goals))
        history=turns(frames)
        # Keep parallel candidates for ambiguous and repeated terms without
        # converting a strong appearance match to an instruction update.
        self.latest=dict(t=t,target=goal,active=focus,approach=approach,departed=departed,
                         turns=history[-3:],candidates=list(refs.values()))
        return self.latest


def endpoint_role(text,mention):
    """Restrict endpoint evidence to the intended phrase or the final transition.

    A turn reference, a landmark on the other side of the goal, and a landmark
    that still precedes another imperative cannot serve as the destination.
    Preserve the full wording for manual review when the parse is indeterminate.
    """
    parts=clauses(text)
    cid=mention['clause']
    span=parts[cid]['span']
    lo,hi=mention['offset']
    if span[lo:hi]!=mention['span']:raise ValueError('unanchored reference')
    prior=span[:lo].lower()
    suffix=' '.join([span[hi:]]+[p['span'] for p in parts[cid+1:]]).lower()
    move=r'\b(?:(?:continue|turn|travel|walk|head|pass|enter|leave|go|cross|proceed|exit|take|veer|follow)\b|(?:when|until|once)\s+you\b)'
    if re.search(move,suffix) or STOP.search(suffix):return 'intermediate'
    # "Stop to the left of the door" uses the door to triangulate a spot,
    # whereas "stop by the door on your left" still names the target directly.
    if re.search(r'\b(left|right|other side|opposite side)\s+of\b|\b(?:with|beside which)\b',prior):
        return 'reference'
    if mention['at_stop']:return 'direct'
    if re.search(r'\b(at|after|before|past)\b',prior) and re.search(r'\b(turn|take)\b',prior):
        return 'intermediate'
    if re.search(r'\b(through|into|enter|toward|towards|reach|inside)\b',prior):
        return 'final_transition'
    return 'uncertain'
