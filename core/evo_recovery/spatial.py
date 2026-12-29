"""Causal, single-episode topological evidence for frozen VLN supervision.

Image inputs are per-frame front views (160x120 gray) and normalized SigLIP
keyframe descriptors. Places are local view neighbourhoods, not world poses.
Only move observations can extend a path. A place guess never awards progress.
"""
import re
from collections import Counter
from copy import deepcopy

import cv2
import numpy as np


def words(s):
    return re.findall('[a-z0-9]+',s.lower())


def terms(s):
    # Positive mentions only. Evidence for a view, not for a crossing.
    hits = []
    for phrase in re.split(r'[.;,]|\b(?:but|while|however)\b',s.lower()):
        if re.search(r"\b(no|not|without|must|should|need|requires?|cannot|unseen|missing)\b",phrase):
            continue
        hits.extend(re.findall(r'\b(?:living room|dining room|bedroom|bathroom|kitchen|office|hallway|corridor|lobby|'
                               r'balcony|patio|staircase|stairs|landing|doorway|door|entrance|archway|window|'
                               r'sofa|couch|chair|table|desk|counter|sink|island|bed|mirror|toilet|bathtub|'
                               r'carpet|rug|fireplace|piano|pool|painting|sculpture|plant|lamp|closet|shelf|'
                               r'bookshelf|cabinet|railing|banister|bench|refrigerator|fridge|tv)s?\b',phrase))
    alias={'couch':'sofa','corridor':'hallway','stairs':'staircase','fridge':'refrigerator',
           'entrance':'door','doorway':'door'}
    return list(dict.fromkeys(alias.get(w,alias.get(w.rstrip('s'),w.rstrip('s'))) for w in hits))


def clauses(text):
    """Lossless spans. English boundaries are heuristic, never proof of completion."""
    parts = re.split(r'(?<=[.!?;])\s+|(?<=,)\s+(?=(?:then|turn|walk|go|head|take|pass|stop|wait)\b)|'
                     r'\s+(?=(?:and |then )(?:turn|walk|go|head|take|pass|enter|stop|wait)\b)',text,flags=re.I)
    result=[]
    offset=0
    for part in parts:
        if not words(part):continue
        end=offset+len(words(part))
        relations=[name for name,pat in (
            ('stop',r'\b(stop|wait|halt|stand)\b'),('pass',r'\b(pass|past|by)\b'),
            ('enter',r'\b(enter|into|through)\b'),('turn',r'\b(turn|left|right)\b'),
            ('ordinal',r'\b(first|second|third|last|next|[123](?:st|nd|rd))\b'),
            ('reference',r'\b(again|previous|same|just passed|earlier)\b'),
            ('return',r'\b(retrace|return|back to|back through|back down|came from|go back|walk back)\b'))
            if re.search(pat,part,re.I)]
        i=len(result)
        result.append(dict(id=i,span=part,end_word=end,relation=relations or ['travel'],
                           prerequisites=list(range(i)),status='pending',reference_visit=None,
                           support=[],contradict=[]))
        offset=end
    if not result or words(' '.join(r['span'] for r in result))!=words(text):
        raise ValueError('instruction partition changed')
    return result


def motion(a,b,act):
    """Sparse optical flow. Unknown and rotation do not count as traversal."""
    if cv2.norm(a,b,cv2.NORM_L1)/a.size <= 1.0:
        return 'static'
    points=cv2.goodFeaturesToTrack(a,60,.015,7)
    if points is None or len(points)<9:return 'unknown'
    q,valid,err=cv2.calcOpticalFlowPyrLK(a,b,points,None,winSize=(17,17),maxLevel=2)
    keep=(valid.ravel()>0)&(err.ravel()<24)
    if keep.sum()<8:return 'unknown'
    p=points[keep,0]
    shift=q[keep,0]-p
    if act!=1:
        return 'rotation' if np.median(shift[:,0])*(1 if act==2 else -1)>3 else 'unknown'
    offset=p-(79.5,59.5)
    expansion=(shift*offset).sum(1)/np.maximum(np.linalg.norm(offset,axis=1),1)
    if np.median(expansion)>.5 and (expansion>0).mean()>=.6:return 'advanced'
    if np.median(np.linalg.norm(shift,axis=1))<.35:return 'static'
    return 'unknown'


def geometry(a,b):
    """Independent geometric check after appearance retrieval. Unknown on weak texture."""
    detector=cv2.ORB_create(nfeatures=250,edgeThreshold=9,patchSize=21,fastThreshold=10)
    ka,da=detector.detectAndCompute(a,None)
    kb,db=detector.detectAndCompute(b,None)
    if min(len(ka),len(kb))<15:return None
    pairs=cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(da,db,k=2)
    good=[x for x,y in pairs if x.distance<.76*y.distance]
    if len(good)<10:return None
    src=np.float32([ka[m.queryIdx].pt for m in good])
    dst=np.float32([kb[m.trainIdx].pt for m in good])
    mat,mask=cv2.estimateAffinePartial2D(src,dst,method=cv2.RANSAC,ransacReprojThreshold=3)
    if mat is None:return None
    valid=mask.ravel().astype(bool)
    if valid.sum()<10 or valid.mean()<.6:return None
    cover=cv2.contourArea(cv2.convexHull(src[valid]))/a.size
    scale=float(np.linalg.norm(mat[:,0]))
    delta=float(np.median(np.linalg.norm(src[valid]-dst[valid],axis=1)))
    return dict(inliers=int(valid.sum()),coverage=round(cover,4),scale=round(scale,4),
                shift=round(delta,2),aligned=bool(.86<=scale<=1.16 and delta<=13 and cover>=.07))


class RouteMemory:
    def __init__(self,instruction,budget=500):
        self.instruction=instruction
        self.budget=budget
        self.clauses=clauses(instruction)
        self.permits_return=any('return' in a['relation'] for a in self.clauses)
        self.frames=[]
        self.windows=[]
        self.places=[]
        self.visits=[]
        self.edges=[]
        self.events=[]
        self.progress=[]
        self.mentions=[]
        self.transitions=[]
        self.confirmed_at=0
        self.turns=[]
        self.prefix_len=0
        self.anchor=0
        self.advanced=0
        self.last_gray=None
        self.views=[]
        self.current=None
        self.pending_turn=[]
        self.pending_path=[]
        self.closed=False

    def event(self,t,kind,**kw):
        self.events.append(dict(t=t,kind=kind,**kw))

    def snapshot(self):
        return deepcopy(dict(instruction=self.instruction,frames=self.frames,windows=self.windows,
                         places=self.places,visits=self.visits,edges=self.edges,events=self.events,
                         clauses=self.clauses,updates=self.progress,anchor=self.anchor,
                         turns=self.turns,mentions=self.mentions,transitions=self.transitions,
                         progress_at=self.confirmed_at,budget=self.budget,closed=self.closed))

    def _match(self,t,feature,gray):
        """Re-identify only after real travel, visual departure and return."""
        prior=[r for r in self.views if self.advanced-r['advanced']>=5 and t-r['t']>=8]
        if not prior:return []
        sims=np.stack([r['feature'] for r in prior])@feature
        candidates=[]
        for j in np.argsort(-sims,kind='stable')[:3]:
            r=prior[j]
            if sims[j]<.925:break
            between=[v for v in self.views if r['t']<v['t']<t]
            distinct=any(float(v['feature']@feature)<sims[j]-.065 for v in between)
            if not distinct:continue
            g=geometry(r['gray'],gray)
            old=self.visits[r['visit']]
            parent=old['parent_visit']
            same_in=parent is not None and self.current==self.visits[parent]['place_id']
            # Different approaches cannot be collapsed by cosine similarity alone.
            agree=g is not None and g['aligned'] and (same_in or
                    (g['coverage']>=.12 and g['shift']<=6 and g['inliers']>=18))
            candidates.append(dict(visit=r['visit'],frame=r['t'],place_id=old['place_id'],
                              similarity=round(float(sims[j]),4),geometry=g,predecessor_agrees=same_in,
                              accepted=agree))
        if len({r['place_id'] for r in candidates if r['accepted']})>1:
            for r in candidates:r['accepted']=False
        return candidates

    def _arrive(self,t,gray,feature,kind,reason):
        parent=len(self.visits)-1 if self.visits else None
        moved=[r['frame'] for r in self.pending_path if r['motion']=='advanced']
        attempted=[r for r in self.pending_path if r['executed']=='forward']
        blocked=len(attempted)>=2 and all(r['motion']=='static' for r in attempted)
        cand=self._match(t,feature,gray) if moved else []
        match=next((r for r in cand if r['accepted']),None)
        prev=self.current
        if match:self.current=match['place_id']
        elif prev is None or moved or (attempted and any(x['motion']=='unknown' for x in attempted)):
            self.current=len(self.places)
            self.places.append(dict(place_id=self.current,visits=[],landmarks=[],exits=[],
                                    location='start' if prev is None else 'moved' if moved else 'uncertain'))
        # Turns and static attempts add a view without introducing a new place.
        vid=len(self.visits)
        turn=self.pending_turn[-1] if self.pending_turn else None
        heading='aligned_to_prior_view' if match else (turn['side'] if turn and turn['observed'] else 'unknown')
        record=dict(visit_id=vid,place_id=self.current,parent_visit=parent,frame=t,reason=reason,
                    enter_heading=heading,turn_ref=turn['end'] if turn else None,
                    evidence_frames=sorted(set(moved+[t]+([match['frame']] if match else []))),
                    candidates=cand,landmark_instances=[],exits=[],advanced=self.advanced)
        self.visits.append(record)
        self.places[self.current]['visits'].append(vid)
        if parent is not None and attempted:
            state='traversed' if moved else 'blocked' if blocked else 'uncertain'
            edge=dict(id=len(self.edges),source=prev,target=self.current if moved else None,
                      from_visit=parent,to_visit=vid,side=turn['side'] if turn and turn['observed'] else 'unknown',
                      state=state,evidence=moved or [r['frame'] for r in attempted])
            self.edges.append(edge)
            self.places[prev]['exits'].append(edge['id'])
            self.visits[parent]['exits'].append(edge['id'])
            if blocked:self.event(t,'blocked',edge=edge['id'])
            self.pending_turn=[]
        if match and prev!=self.current:
            self.event(t,'revisit',visit=vid,prior=match['visit'],frame=match['frame'],
                       place=self.current,predecessor_agrees=match['predecessor_agrees'])
        elif cand and not match:
            self.event(t,'ambiguous_place',visit=vid,frames=[c['frame'] for c in cand])
        self.views.append(dict(t=t,feature=feature,gray=gray,advanced=self.advanced,visit=vid))
        self.pending_path=[]

    def push(self,t,action,gray,feature=None,boundary=False):
        if self.closed or t!=len(self.frames) or t>self.budget or (action is None)!=(t==0):
            raise ValueError('noncausal or closed stream')
        if t and action not in (1,2,3):raise ValueError('STOP is a proposal, not an action')
        kind=motion(self.last_gray,gray,action) if t else 'start'
        self.last_gray=gray
        if kind=='advanced':self.advanced+=1
        record=dict(frame=t,actor='expert' if t else 'start',executed=('stop','forward','left','right')[action] if t else None,
                    observation_ref=t,pose_source='rgb_only',motion=kind,budget=self.budget-t)
        self.frames.append(record)
        self.pending_path.append(record)
        if action in (2,3):
            side=record['executed']
            if self.turns and self.turns[-1]['end']==t-1 and self.turns[-1]['side']==side:
                self.turns[-1]['end']=t
                self.turns[-1]['observed']|=kind=='rotation'
            else:
                self.turns.append(dict(start=t-1,end=t,side=side,observed=kind=='rotation'))
                self.pending_turn.append(self.turns[-1])
        if feature is not None:
            reason='start' if not t else 'window' if boundary else 'turn' if action in (2,3) else 'approach'
            self._arrive(t,gray,feature,kind,reason)

    def _annotate(self,vis,w):
        t=w['end']
        observed=w['read']['observed']
        place=self.places[vis['place_id']]
        shown=w.get('views') or [t]
        if min(shown)<0 or max(shown)>t:raise ValueError('invalid observed views')
        actual=[r['frame'] for r in self.frames[w['start']+1:t+1] if r['motion']=='advanced']
        # A caption covers a window. Preserve separately named mentions and their
        # uncertainty. A nearby second door cannot inherit the first door's ID.
        prev=self.windows[-1] if self.windows else None
        duplicate=prev is not None and prev['read']['observed'].lower()==observed.lower()
        labels=terms(observed)
        for phrase in re.split(r'[.;,]|\b(?:but|while|however)\b',observed.lower()):
            names=terms(phrase)
            if not names:continue
            pattern=r'\b(doorway|entrance|archway|door|staircase|stairs)s?\b'
            hits=list(re.finditer(pattern,phrase))
            refs=[(x,None) for x in names if x not in ('door','staircase','archway')]
            refs.extend((terms(m[1])[0],m) for m in hits if terms(m[1])[0] in names)
            for label,m in refs:
                side='unknown'
                relation='mention'
                if m is not None:
                    before,after=phrase[:m.start()],phrase[m.end():]
                    d=(re.match(r'\s+(?:to|on|at)\s+(?:the |its |your )?(left|right)\b',after)
                       or re.search(r'\b(left|right)(?:-hand| hand)?\s+(?:(?:open|closed) )?$',before))
                    if d:side=d[1]
                    if re.search(r'\b(through|entered|crossed)(?:\s+\w+){0,4}\s*$',before):relation='crossing_claim'
                    elif re.search(r'\b(passed|past)(?:\s+\w+){0,4}\s*$',before):relation='passing_claim'
                    elif re.search(r'\b(facing|towards?|approaching|ahead)\b',before):relation='approach'
                ident=len(self.mentions)
                mention=dict(id=ident,label=label,place=vis['place_id'],visit=vis['visit_id'],t=t,
                             side=side,relation=relation,observation_frames=list(shown),
                             source='window_caption',duplicate_reading=duplicate,
                             scope='local_mention',instance_verified=False)
                self.mentions.append(mention)
                place['landmarks'].append(ident)
                vis['landmark_instances'].append(ident)
                if m is None:continue
                if relation in ('crossing_claim','passing_claim'):
                    links=[e['id'] for e in self.edges if e['state']=='traversed' and
                           e['evidence'][-1]>w['start']]
                    # The text can nominate a crossing *along* the path. Do not
                    # label a specific traversed edge or increment an ordinal.
                    self.transitions.append(dict(mention=ident,window=[w['start'],t],
                        edges=links,observed_advance=actual,kind=relation,
                        status='possible' if actual and links and not duplicate else 'unverified'))
                    continue
                edge=dict(id=len(self.edges),source=self.current,target=None,from_visit=vis['visit_id'],
                          to_visit=None,state='seen',side=side,name=label,evidence=list(shown),
                          mention=ident)
                self.edges.append(edge)
                vis['exits'].append(edge['id'])
                place['exits'].append(edge['id'])
        return labels

    def _update(self,i,state,frames,vid,reason):
        clause=self.clauses[i]
        if any(not 0<=f<len(self.frames) for f in frames) or not frames or not 0<=vid<len(self.visits):raise ValueError('invalid evidence')
        if state=='confirmed' and any(self.clauses[k]['status']!='confirmed' for k in clause['prerequisites']):
            raise ValueError('out of order confirmation')
        old=clause['status']
        if old=='confirmed' and state=='tentative':return
        key='contradict' if state=='disputed' else 'support'
        clause[key]=sorted(set(clause[key]+frames))
        if state in ('confirmed','tentative'):clause['reference_visit']=vid
        clause['status']=state
        self.progress.append(dict(id=i,t=self.frames[-1]['frame'],before=old,after=state,
                                  evidence=frames,visit=vid,reason=reason))
        if state=='disputed':
            for dep in self.clauses[i+1:]:
                if dep['status']!='pending':
                    self.progress.append(dict(id=dep['id'],t=self.frames[-1]['frame'],before=dep['status'],
                                              after='pending',visit=vid,evidence=frames,reason='dependency_reopened'))
                    dep['status']='pending'
                    dep['reference_visit']=None

    def active(self):
        return next((c for c in self.clauses if c['status']!='confirmed'),self.clauses[-1])

    def review(self,w,base):
        t=w['end']
        if self.closed or t!=len(self.frames)-1 or self.visits[-1]['frame']!=t or w['start']!=(self.windows[-1]['t'] if self.windows else 0):
            raise ValueError('window not aligned')
        vis=self.visits[-1]
        vid=vis['visit_id']
        labels=self._annotate(vis,w)
        seg=w.get('segment',{})
        if seg and any(not 0<=f<=t for f in seg.get('views',[])):
            raise ValueError('invalid segment views')
        if seg.get('valid') and seg.get('verdict')=='ON_ROUTE':
            prefix=words(seg['prefix'])
            if self.prefix_len<len(prefix) and prefix==words(self.instruction)[:len(prefix)]:
                self.prefix_len=len(prefix)
                self.anchor=t
                self.confirmed_at=t
                for c in self.clauses:
                    if c['end_word']>len(prefix) or 'stop' in c['relation']:break
                    if c['status']!='confirmed':
                        self._update(c['id'],'confirmed',seg.get('views') or [t],vid,'validated_prefix')
        active=self.active()
        if seg.get('verdict')=='OFF_ROUTE':
            self._update(active['id'],'disputed',seg.get('views') or [t],vid,'segment_conflict')
        elif active['status']=='pending' and set(labels)&set(terms(active['span'])):
            self._update(active['id'],'tentative',[t],vid,'landmark_visible')
        row=dict(t=t,visit=vid,place=self.current,read=deepcopy(w['read']),base=base,labels=labels,
                 anchor=self.anchor,stop=bool(w['stop']),advanced=self.advanced)
        self.windows.append(row)
        recent=[e for e in self.events if w['start']<e['t']<=t and e['kind']=='revisit']
        if recent and not self.permits_return:
            match=recent[-1]
            # A return without evidence of conflict cannot erase accepted progress.
            if base and (w['initial'] or seg.get('verdict')=='OFF_ROUTE'):
                for c in self.clauses:
                    if c['status']=='confirmed' and c['reference_visit']>match['prior']:
                        self._update(c['id'],'disputed',[match['frame'],match['t'],t],vid,'return_with_conflict')
                        self.anchor=match['frame']
                        self.prefix_len=self.clauses[c['id']-1]['end_word'] if c['id'] else 0
                        break
        row.update(anchor=self.anchor,active=self.active()['id'],status=self.active()['status'],
                   displayed=list(w.get('views',[t])),source=w['start'],
                   proposal='stop' if w['stop'] else None)
        if w['stop']:self.closed=True
        return self.readout(w)

    def readout(self,w):
        """Retrieve diverse evidence based only on the current state."""
        row=self.windows[-1]
        t=row['t']
        turns=[a for a in self.turns if a['observed'] and a['end']-a['start']>=2]
        revisits=[e for e in self.events if e['kind']=='revisit']
        recent=[e for e in revisits if t-e['t']<=16]
        active=self.active()
        goal=set(terms(self.clauses[-1]['span']))
        prior=[v for v in self.windows[:-1] if goal.intersection(v['labels'])]
        goal_here=bool(goal.intersection(row['labels']))
        displaced=bool(prior and not goal_here and row['advanced']-prior[-1]['advanced']>=5 and
                       prior[-1]['place']!=row['place'])
        stale=0
        for a in reversed(self.frames):
            if a['motion']=='advanced':break
            stale+=int(a['motion']=='static' and a['executed']=='forward')
        current_steps=[a for a in self.frames[w['start']+1:] if a['motion']=='advanced']
        direct=any(e['kind']=='blocked' and e['t']>w['start'] for e in self.events)
        repeated=bool(recent and not self.permits_return)
        boundaries=[e for e in self.edges if e['state']=='traversed']
        mismatches=[v for v in self.windows if v['base'] or v['read']['route']=='wrong']
        picks=[t]
        def add(*indices):
            for i in indices:
                if i is not None and 0<=i<=t and i not in picks and len(picks)<8:picks.append(i)
        if recent:add(recent[-1]['frame'],recent[-1]['t'])
        if turns:add(turns[-1]['start'],turns[-1]['end'])
        if prior:add(prior[-1]['t'])
        if mismatches:add(mismatches[-1]['t'])
        add(self.anchor)
        if active['reference_visit'] is not None:add(self.visits[active['reference_visit']]['frame'])
        for e in reversed(boundaries[-2:]):add(self.visits[e['from_visit']]['frame'])
        if len(turns)>1:add(turns[-2]['start'])
        # Fill remaining slots by temporal coverage of actual views.
        frames=[v['frame'] for v in self.visits]
        while len(picks)<min(8,len(frames)):
            remaining=set(frames)-set(picks)
            if not remaining:break
            add(max(sorted(remaining),key=lambda i:min(abs(i-j) for j in picks)))
        return dict(t=t,place=self.current,visit=row['visit'],active=active['id'],state=active['status'],
                    frames=sorted(picks),revisit=repeated,revisits=len(revisits),
                    revisit_frames=[recent[-1]['frame'],recent[-1]['t']] if recent else [],
                    allow_return=self.permits_return,blocked=direct,static=stale,
                    advanced=len(current_steps),traversals=len(boundaries),
                    goal_seen=bool(prior),goal_here=goal_here,goal_left=displaced,
                    past_goal=prior[-1]['t'] if prior else None,
                    turn=[turns[-1]['start'],turns[-1]['end']] if turns else [],
                    anchor=self.anchor,turns=len(turns))

    def handoff_context(self):
        """Read evidence for later recovery. Never chooses an action or rewrites a task."""
        if not self.windows:
            raise ValueError('a reviewed window is required')
        return recovery_evidence(self.snapshot())


def recovery_evidence(memory):
    """Read a saved prefix. Edges describe observations, not a guaranteed return path."""
    v=memory['visits']
    t=memory['windows'][-1]['t']
    if t!=memory['frames'][-1]['frame'] or t!=v[-1]['frame']:
        raise ValueError('requires an aligned snapshot')
    active=next((c for c in memory['clauses'] if c['status']!='confirmed'),memory['clauses'][-1])
    anchor=memory['anchor']
    prior=next((item for item in reversed(v) if item['frame']<=anchor),v[0])
    path=[edge for edge in memory['edges'] if edge['state']!='seen' and edge['from_visit']>=prior['visit_id']]
    def vicinity(entry):
        place=memory['places'][entry['place_id']]
        exits=[memory['edges'][i] for i in place['exits']]
        return dict(visit=entry['visit_id'],frame=entry['frame'],place=place['place_id'],
                    heading=entry['enter_heading'],heading_reference=entry['turn_ref'],
                    candidate_places=entry['candidates'],
                    mentions=[memory['mentions'][i] for i in place['landmarks']],
                    observed_only=[e for e in exits if e['state']=='seen'],
                    departures=[e for e in exits if e['state']!='seen'])
    return deepcopy(dict(at=t,proposal=memory['windows'][-1]['proposal'],
                         budget_left=memory['frames'][-1]['budget'],
                         instruction=memory['instruction'],target=active,
                         prerequisites=[memory['clauses'][i] for i in active['prerequisites']],
                         remaining=memory['clauses'][active['id']:],
                         unresolved_after=anchor,anchor=vicinity(prior),current=vicinity(v[-1]),
                         path_observations=path,transitions=[z for z in memory['transitions']
                                                            if z['window'][1]>=anchor],
                         unresolved_connections=[e['id'] for e in path if e['state']!='traversed'],
                         return_verified=False))
