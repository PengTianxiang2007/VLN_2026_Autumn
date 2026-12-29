"""The recovery agent consumes only observed frames, executed actions and instruction spans."""
import re

from core.evo_recovery.structured import obj,INT,TEXT
from core.evo_recovery.memory import uniform
from core.evo_recovery.m192_memory import history, junctions
from core.evo_recovery.m192_online import LiveMonitor
from core.evo_continuation.reentry import letters

DIRECTIONS=dict(STAY=0,AHEAD=0,SLIGHT_LEFT=-3,LEFT=-6,SLIGHT_RIGHT=3,RIGHT=6,AROUND=12)
REVIEW="""Check a paused indoor navigation agent. Read the original command and the numbered
clauses, then the images in chronological order. Last image is current. F tries 25 cm,
L/R turn 15 degrees. Seeing a room does not prove entry. Earlier claims can be wrong.
Give a decision grounded in a displayed image.
KEEP if uncertain, on course, self-correcting, or plausibly within a few steps of the
specified stopping place (even if facing away). A pending stop has NOT occurred.
Reject it only when something concrete is still missing or the location is wrong.
FIX if a wrong exit, missed landmark, false stop, looping or overshoot is visible.
evidence: one displayed frame ID supporting the decision. fact: one short observation.
anchor: choose one offered frame. Prefer the current view when the proper way is still
available here. Otherwise choose a view just before entering the wrong room or missing
the required turn, where the intended exit is identifiable. The robot can retrace to it.
next: one-based FIRST required clause that still needs execution. Roll back if necessary.
A visible destination is not completion. Keep the final stopping requirement.
cue: optional very short English approach from the CURRENT view to start this clause,
such as "Turn around and return through the doorway". The remaining clauses including
next will be appended VERBATIM. Do not restate them, predict future sights, or add STOP.
direction: imagine being back at anchor with its pictured heading. Which way starts
the required path? SLIGHT means 45 degrees, LEFT/RIGHT 90 degrees, AROUND 180 degrees.
Use STAY if making a physical move there is unjustified. No rationale beyond fact."""
SCHEMA=obj(decision=dict(enum=['KEEP','FIX']),evidence=INT,fact=TEXT,anchor=INT,next=INT,
           cue=TEXT,direction=dict(enum=list(DIRECTIONS)))
ORIENT="""The robot just made a bounded correction. Last image is the current front view.
Check the first instruction clause still needed here, in original order. A turn or a
visible doorway does not establish passage. Give the one-based next clause and, only
if necessary, a short English approach cue from the CURRENT view. Earlier plans can be
wrong. The software appends that clause and the rest of the original text verbatim.
Do not repeat any clause or add an extra final stop. If no approach is needed use an
empty cue. If already at the goal keep the final clause."""
ORIENT_SCHEMA=obj(next=INT,cue=TEXT)
JUDGE="""Check the specific required clause against the observed actions and front images.
F is an attempted 25 cm movement, L/R are turns, S is an actual stop. Being able to see
a landmark or turning toward it does not count as passing, entering or arriving.
Return PASS only with clear progress THROUGH the required exit or PAST the required
landmark in the right direction. Show a before and an after frame. STOP requires an S
at the right place. Use CONFLICT for positive evidence of the wrong choice or a wrong
stop. Use UNKNOWN when ambiguous, only visible, already done at start, or not yet
established. Both frame numbers must be from the given views. Cite one short observation."""
JUDGE_SCHEMA=obj(event=dict(enum=['PASS','STOP','CONFLICT','UNKNOWN']),before=INT,after=INT,cue=TEXT)


class GroundedMonitor(LiveMonitor):
    """Allow a review in conflict to revoke proofs, but never write new completed steps."""
    def _review(self,start,end,stop):
        p=self.memory['progress']
        old=p['proof'][:]
        row=super()._review(start,end,stop)
        if not stop and row['verdict']!='ok':
            proof=old[:len(p['proof'])]
            p['proof']=proof
            p['current']=len(proof)+1 if len(proof)<len(p['goals']) else None
            row['proof']=proof
        return row


def command(progress,k,cue):
    """Cut the raw instruction at the original word. Always include the last original clause."""
    text,goals=progress['instruction'],progress['goals']
    if not 1<=k<=len(goals):raise ValueError('Invalid suffix')
    offset=sum(len(x.split()) for x in goals[:k-1])
    first=list(re.finditer(r'\S+',text))[offset].start()
    suffix=text[first:]
    cue=' '.join(cue.split()).strip(' .?!')
    norm=lambda s:' '.join(re.findall(r'\w+',s.lower()))
    if (len(cue.split())>16 or not norm(cue) or norm(cue) in norm(suffix)
            or re.search(r'\b(?:stop|wait|halt)\b',cue,re.I)
            or any(len(norm(g).split())>=3 and norm(g) in norm(cue) for g in goals[k-1:])):
        cue=''
    return (cue+'. ' if cue else '')+suffix


def turn(n):
    steps=(n+12)%24-12
    return (['right'] if steps>0 else ['left'])*abs(steps)


def retrace(actions,start,blocked=()):
    """Invert only translated displacements. Finish at the recorded visual heading."""
    heading=0
    track=[]
    for i in range(start,len(actions)):
        a=actions[i]
        if a=='forward':
            if i not in blocked:track.append(heading)
        else:heading+=dict(left=-1,right=1)[a]
    out=[]
    for angle in reversed(track):
        facing=angle+12
        out.extend(turn(facing-heading))
        out.append('forward')
        heading=facing
    out.extend(turn(-heading))
    return out


def visual_gap(trace,i,j):
    from PIL import Image,ImageChops,ImageStat
    with Image.open(trace.image(i)) as a,Image.open(trace.image(j)) as b:
        diff=ImageChops.difference(a.convert('RGB').resize((64,48)),b.convert('RGB').resize((64,48)))
        return sum(ImageStat.Stat(diff).mean)/3.


def starts(trace,memory,actions):
    """Rank only time indices; there is no persistent textual case database."""
    t=trace.frame
    hist=history(memory)
    cur=hist[-1]
    prev=hist[-2] if len(hist)>1 else cur
    p=memory['progress']
    fork=max((r['at'] for r in junctions(memory) if r['at']<t),default=None)
    last_ok=next((r['end'] for r in reversed(hist) if not r['stop'] and r['verdict']=='ok'),None)
    picks=[t,fork,*p['proof'][-1:],last_ok,prev['start'],cur['start'],prev.get('evidence'),
           cur.get('evidence'),0]
    ids=list(dict.fromkeys(i for i in picks if i is not None and 0<=i<=t))[:8]
    ids=sorted(ids+uniform([i for i in range(t+1) if i not in ids],8-len(ids)))
    blocked={i for i in range(max(0,t-64),t)
             if actions[i]=='forward' and visual_gap(trace,i,i+1)<.5}
    paths={t:[]}
    for i in ids:
        if not 0<t-i<=64:continue
        seq=retrace(actions,i,blocked)
        if 'forward' in seq and len(seq)<=min(52,trace.left-1):paths[i]=seq
    data=dict(instruction=p['instruction'],clauses=p['goals'],completed_hint=len(p['proof']),
              last_choice_view=fork,current=t,anchors=sorted(paths),
              between_views=[letters(actions[i:j]) for i,j in zip(ids,ids[1:])])
    return ids,paths,data


def assess(ask,trace,memory,actions,proposal):
    ids,paths,data=starts(trace,memory,actions)
    data['pending']=letters(proposal['actions'])
    ans=ask(trace,'assess',ids,data,REVIEW,schema=SCHEMA,fixed_spacing=True)['answer']
    k=ans['next']
    if ans['decision']!='FIX' or ans['evidence'] not in ids or not 1<=k<=len(data['clauses']):
        return None
    b=ans['anchor'] if ans['anchor'] in paths else trace.frame
    orient=ans['direction'] if ans['anchor']==b else 'STAY'
    steer=turn(DIRECTIONS[orient])+(['forward']*2 if orient not in ('STAY','AROUND') else [])
    steer=steer[:max(0,min(64,trace.left-1)-len(paths[b]))]
    return dict(frame=trace.frame,anchor=b,evidence=ans['evidence'],next=k,views=ids,
                event=data['clauses'][k-1],direction=orient,back=paths[b],steer=steer,
                text=command(memory['progress'],k,ans['cue']),fact=ans['fact'])


def after_motion(ask,trace,p,event,actions):
    t,b,h=event['frame'],event['anchor'],trace.frame
    ids=sorted(set([t,b,h,event['evidence'],t+len(event['back']),max(t,h-3)]))
    ids=sorted(ids+uniform([i for i in range(t+1,h) if i not in ids],8-len(ids)))
    data=dict(instruction=p['instruction'],clauses=p['goals'],anchor=b,interrupted_at=t,
              first_open_hint=event['next'],external=letters(actions[t:]))
    ans=ask(trace,'orient',ids,data,ORIENT,schema=ORIENT_SCHEMA,fixed_spacing=True)['answer']
    k=ans['next']
    if not 1<=k<=len(p['goals']):k=event['next']
    return command(p,k,ans['cue'])


def verify(ask,trace,original,event,h,actions):
    t=event['frame']
    end=min(h+16,len(actions))
    ids=sorted({t,h,end,event['evidence']})
    ids=sorted(ids+uniform([i for i in range(t+1,end) if i not in ids],8-len(ids)))
    data=dict(instruction=original,required=event['event'],start=t,handback=h,
              actions=letters(actions[t:end]))
    ans=ask(trace,'verify',ids,data,JUDGE,schema=JUDGE_SCHEMA,fixed_spacing=True)['answer']
    i,j=ans['before'],ans['after']
    label='unknown'
    if i in ids and j in ids and t<=i<j<=end:
        if ans['event']=='CONFLICT':label='conflict'
        elif ans['event']=='STOP' and actions[j-1]=='stop':label='expert'
        elif ans['event']=='PASS':
            # An event straddling transfer needs actual forward evidence from the credited agent.
            begin=max(h,i) if j>h else i
            moved=any(actions[u]=='forward' and visual_gap(trace,u,u+1)>=.5 for u in range(begin,j))
            if moved:label='expert' if j>h else 'external'
    return dict(answer=ans,label=label,views=ids)
