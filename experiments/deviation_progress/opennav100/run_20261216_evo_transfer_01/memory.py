"""Causal event memory. Never write a reviewer decision back into the base monitor."""
from methods import enum
PROMPT="""Audit an indoor navigation trajectory from ordered front views. F means a forward attempt, L/R a turn. Compare the original route with the ACTUAL transitions, not camera orientation alone. The recorded prefix is tentative and may be mistaken. Reopen it if contradicted. Match turns to their correct landmark instance and approach. Some landmarks may be out of view. Copy a short exact instruction clause and describe the strongest transition evidence in under 25 words.
During travel use wrong only for a committed wrong exit, reversal, or clearly passing a required turn or destination. Unfinished progress and temporary scanning are normal.
At proposed STOP judge the final LOCATION. Allow a neighborhood of roughly three metres, including just beyond or beside the landmark. A nearby valid finish takes precedence over past detours. Wrong requires clear incompatible room, substantial missing travel, or overshoot beyond the neighborhood. An unseen object alone is uncertain. Name the frames that best establish the conclusion."""
class Memory:
    def __init__(self):
        self.anchor=0
        self.prefix=''
        self.dispute=None
        self.last=0
        self.closed=False
    def review(self,r,w):
        t=w['end']
        a=r.case['actions'][:t]
        seg=w.get('segment',{})
        if seg.get('valid'):
            self.anchor=t
            self.prefix=seg['prefix']
            self.dispute=None
        elif seg.get('verdict')=='OFF_ROUTE' and self.dispute is None:
            self.dispute=t
        if self.closed:return
        level=max(w['route_level'],w['stop_level'])
        self.closed=level>=2
        if not w['stop'] and level<2 and not (
            (level or self.dispute is not None) and a[self.last:].count(1)>=8):
            return
        self.last=t
        start=min(self.anchor,self.dispute if self.dispute is not None else t)
        # Retrieve both sides of recent turns with translation, plus older
        # evidence at the disputed boundary and coverage of the approach.
        turns=[i for i in range(1,t) if a[i]==1 and a[i-1]!=1]
        ids={t,start,w['start']}
        if self.dispute is not None:ids.add(self.dispute)
        for i in turns[-2:][::-1]:
            j=i
            while j and a[j-1]!=1:j-=1
            for k in (i,j):
                if len(ids)<7:ids.add(k)
        candidates=list(range(max(0,min(ids)-12),t))
        while len(ids)<8 and len(ids)<len(candidates)+1:
            ids.add(max(candidates,key=lambda i:min(abs(i-j) for j in ids)))
        ids=sorted(ids)
        text=r.case['instruction']
        data=dict(instruction=text,tentative_prefix=self.prefix,prefix_frame=self.anchor,
                  proposed_stop=w['stop'],commands_from=ids[0],executed=''.join('SFLR'[i] for i in a[ids[0]:]))
        ans=r.ask('event_review',PROMPT,data,ids,dict(clause={'type':'string'},evidence={'type':'string'},
            transition=enum('branch','reverse','overshoot','short','local','following','unclear'),
            verdict=enum('wrong','consistent','uncertain')))
        span=ans['clause'].strip(' ."').casefold()
        w['review']=dict(**ans,ids=ids,anchor=self.anchor,dispute=self.dispute,
            grounded=bool(span and span in text.casefold() and ans['evidence'].strip()))
