"""Shared route history. A physical visit can contain several successive camera views."""
from copy import deepcopy
from .spatial import RouteMemory, recovery_evidence
from .relations import evidence


class NavigationBank(RouteMemory):
    """A one-route bank. Per-view records reference a contiguous visit at a place.

    Numbered frames are observation references in the caller's RGB stream.
    Candidate places and locally named landmarks remain hypotheses. No simulator
    state, navigation scores, absolute coordinates or test-time shared writes.
    """
    def __init__(self,instruction,budget):
        super().__init__(instruction,budget)
        self.stays=[]
        self.candidate_actions=[]
        self.decisions=[]
        self.last_read=None

    def push(self,t,action,gray,feature=None,boundary=False,*,actor='expert',proposal_id=None):
        if actor not in ('expert','external'):
            raise ValueError('invalid actor')
        before=len(self.visits)
        super().push(t,action,gray,feature,boundary)
        self.frames[-1].update(proposal_id=proposal_id,motion_evidence=[t-1,t] if t else [],
                               actor=actor if t else 'start')
        if before!=len(self.visits):
            v=self.visits[-1]
            new=v['place_id']
            if not self.stays or self.stays[-1]['place_id']!=new:
                visit_id=len(self.stays)
                self.stays.append(dict(visit_id=visit_id,place_id=new,
                    parent_visit=visit_id-1 if visit_id else None,
                    enter_heading=v['enter_heading'],entry_view=v['visit_id'],start=t,
                    location_evidence=self.places[new]['location'],views=[]))
            stay=self.stays[-1]
            v['stay_id']=stay['visit_id']
            stay['views'].append(v['visit_id'])
            stay['end']=t
            self.frames[-1].update(stay_id=stay['visit_id'],view_id=v['visit_id'])
        else:
            # Intermediate frames are motion evidence between anchored views.
            self.frames[-1].update(stay_id=None,view_id=None)

    def propose(self,actions,actor='expert',proposal_id=None):
        """An unexecuted proposal, distinct from motion and budget accounting."""
        if self.closed or not self.frames:raise ValueError('outside an active episode')
        if actor not in ('expert','external') or not actions or any(a not in (0,1,2,3) for a in actions):
            raise ValueError('invalid proposal')
        if 0 in actions[:-1]:raise ValueError('action after STOP')
        key=proposal_id if proposal_id is not None else len(self.candidate_actions)
        if any(p['id']==key for p in self.candidate_actions):raise ValueError('reused proposal')
        self.candidate_actions.append(dict(id=key,t=len(self.frames)-1,actor=actor,actions=list(actions)))
        return key

    def review(self,window,base):
        if window['stop']:
            # Offline expert traces disclose STOP, not unexecuted action tails.
            if not any(p['t']==window['end'] and p['actions']==[0] for p in self.candidate_actions):
                self.propose([0])
        return super().review(window,base)

    def retrieve(self,row,actions):
        if row['t']!=len(self.frames)-1:raise ValueError('retrieve at the current boundary only')
        # A shallow, internal read view. The result contains no mutable state references.
        m=dict(visits=self.visits,windows=self.windows,clauses=self.clauses,updates=self.progress,
               edges=self.edges,transitions=self.transitions,events=self.events)
        self.last_read=deepcopy(evidence(m,row,actions))
        return deepcopy(self.last_read)

    def record_decision(self,row,decision,frames,*,elapsed=None):
        t=row['t']
        if not self.windows or self.windows[-1]['t']!=t or t!=len(self.frames)-1:
            raise ValueError('out of sequence')
        if self.decisions and self.decisions[-1]['observed_at']>=t:raise ValueError('duplicate decision')
        if not frames or max(frames)>t or min(frames)<0:raise ValueError('noncausal reference')
        self.decisions.append(dict(observed_at=t,decided_at=t,effective_at=None,seconds=elapsed,
            active=row['active'],position=self.current,physical_visit=self.stays[-1]['visit_id'],
            view=row['visit'],proposed_stop=row['stop'],evidence_end=t,views=list(frames),
            decision=deepcopy(decision)))
        if decision['wide']:
            self.event(t,'alarm' if decision['alarm'] else 'review',reason=decision['reason'],
                       clause=row['active'],view=row['visit'],evidence=list(frames))

    def snapshot(self):
        state=super().snapshot()
        state.update(physical_visits=deepcopy(self.stays),proposals=deepcopy(self.candidate_actions),
                     decisions=deepcopy(self.decisions),retrieved=deepcopy(self.last_read))
        return state

    def handoff_context(self):
        """Minimal read-only recovery view. No planning or change in control."""
        snapshot=self.snapshot()
        out=recovery_evidence(snapshot)
        for name in ('anchor','current'):
            view=out[name].pop('visit')
            out[name].update(view=view,physical_visit=self.visits[view]['stay_id'])
        out.update(retrieved=snapshot['retrieved'],decision=snapshot['decisions'][-1] if self.decisions else None,
                   conflicting_requirements=[c for c in snapshot['clauses'] if c['status']=='disputed'],
                   last_relative_turn=snapshot['turns'][-1] if self.turns else None,
                   candidate_returns=[e for e in snapshot['events'] if e['kind'] in ('ambiguous_place','revisit')])
        return out
