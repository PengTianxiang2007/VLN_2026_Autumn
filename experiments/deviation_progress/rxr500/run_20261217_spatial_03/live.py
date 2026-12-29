"""Single-episode API for landmark review. No evaluator or native state access."""
from copy import deepcopy
import time
from bridge import ROOT,prompts
from core.evo_recovery.landmarks import LandmarkMemory,endpoint_role
from policy_runtime import Prefix,local_delta
from compare_views import Gate,question
from select_policy import PANEL,apply,can_change


class LandmarkOnline:
    """Instantiate with original text and a local encoder or precomputed per-label text vectors."""
    def __init__(self,text,expert,budget,version,ask,classify,verify,text_vectors):
        self.prefix=Prefix(text,expert,budget,ask,classify)
        self.bank=self.prefix.bank
        self.memory=LandmarkMemory(text,**text_vectors)
        self.verify=verify
        self.gate=Gate()
        self.policy=PANEL[version]

    @classmethod
    def with_encoder(cls,text,expert,budget,version,ask,classify,verify,encoder):
        names=prompts(text)
        vectors=dict(labels=names,vectors=encoder(names),scale=encoder.scale,bias=encoder.bias)
        return cls(text,expert,budget,version,ask,classify,verify,vectors)

    def advance(self,w,executed,image,thumbnail):
        tic=time.monotonic()
        t=w['end']
        rep=local_delta(self.prefix.actions+list(executed),w['start'],t,thumbnail)
        record={}
        def read_view(j,embed):
            if j>t:raise ValueError('frame outside prefix')
            gray,descriptor=image(j,embed)
            if embed:record[j]=descriptor
            return gray,descriptor
        r=self.prefix.advance(w,executed,read_view,rep)
        for v in self.bank.visits[len(self.memory.readings):]:
            self.memory.observe(v,record[v['frame']])
        r['landmarks']=self.memory.update(r,self.bank.frames)
        goal=r['landmarks']['target']
        r['goal_role']=endpoint_role(self.bank.instruction,self.memory.mentions[goal['mention']]) if goal else 'unknown'
        expert=self.prefix.expert
        r.update(available=self.gate.due(r,expert),margin=None,attempts=0,probe_s=0)
        ids=r['info']['frames']
        if r['available'] and can_change(r,expert,self.policy):
            q=question(r,self.bank.instruction,self.bank.frames,self.prefix.actions,'timeline')
            ids=q['ids']
            reply=self.verify(q)
            if reply['digest']!=q['digest'] or reply['ids']!=ids:raise ValueError('mismatched reply')
            r.update(margin=reply['margin'],probe_s=reply['seconds'],attempts=reply['attempts'])
        decision=apply(r,expert,self.policy)
        self.bank.record_decision(r,decision,ids,elapsed=time.monotonic()-tic)
        return dict(frame=t,stop=r['stop'],**decision)

    def handoff_context(self):
        result=self.bank.handoff_context()
        result['landmark_candidates']=deepcopy(self.memory.latest)
        result['text_references']=deepcopy(self.memory.mentions)
        result['goal_role']=self.prefix.rows[-1]['goal_role']
        return result

    def snapshot(self):
        result=self.bank.snapshot()
        result['text_references']=deepcopy(self.memory.mentions)
        result['goal_role']=self.prefix.rows[-1]['goal_role']
        result['labels']=list(self.memory.labels)
        result['alignments']=deepcopy(self.memory.readings)
        result['landmark_candidates']=deepcopy(self.memory.latest)
        return result
