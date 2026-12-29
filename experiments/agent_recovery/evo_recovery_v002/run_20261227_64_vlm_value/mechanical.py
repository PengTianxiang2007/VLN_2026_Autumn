"""Counterfactual intervention under the original M192 clock and prompt writers.

Only the reader sees cached judgments. A recovery gets the prior M192 memory
and the current observation stream. Neither policy uses a reference trajectory.
"""
from time import perf_counter
from copy import deepcopy
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[4]))
from prepare import sha,object_id,events
from core.evo_recovery.m192_control import RecoveryEpisode
from core.evo_recovery.m192_online import LiveMonitor
from core.evo_recovery.m192_memory import history
from core.evo_handoff.recovery import retrace,visual_gap
from core.evo_handoff.stream import WithHistory,sample_before

def invert(actions, records, blocked, allowance):
    """Reverse the latest translations. Do not spend the end of a move budget turning in place."""
    assert 0<=allowance<=24 and set(actions)<=set(('forward','left','right'))
    t=len(actions)
    assert records and records[-1]['end']==t
    ok=next((z['end'] for z in reversed(records) if z['end']<t and not z['stop'] and z['verdict']=='ok'),0)
    anchor=max(0,t-64,ok)
    full=retrace(actions,anchor,blocked)
    if 'forward' in full:
        # Arrival rule V: finish with a real attempt to translate.
        n=max([0]+[i+1 for i,a in enumerate(full[:allowance]) if a=='forward'])
        seq=full[:n]
    else:
        # A prefix with no effective forward step can still rotate back to the previous heading.
        seq=full if len(full)<=allowance else []
    return anchor,seq,full.count('forward')

def decision(trace,records,limit):
    t=trace.frame
    commands=[r['executed'] for r in trace.rows[1:]]
    blocked={i for i in range(max(t-64,0),t) if commands[i]=='forward' and visual_gap(trace,i,i+1)<.5}
    anchor,seq,n=invert(commands,records,blocked,min(limit,trace.left-1))
    return dict(anchor=anchor,blocked=[i for i in sorted(blocked) if i>=anchor],requested_forwards=n,
                commands=seq,unreversed=n-seq.count('forward'))

def slots(arm,h):
    assert arm in ('B','C') and h>=0
    return sample_before(h) if arm=='C' and h>0 else []

def frame_id(trace):
    x=trace.rows[-1]
    return object_id([x['frame'],x['actor'],x['executed'],x['budget'],sha(trace.image(trace.frame))])

class MatchedReader:
    """Validate actual inputs sequentially. After first alarm, every new observation needs a live answer."""
    def __init__(self,tape,online,shared):
        self.tape=tape
        self.online=online
        self.shared=shared
        self.matched=True
        self.request_count=0
        self.images=self.proposals=0
        self.hits=self.fresh=0

    def observe(self,t):
        if self.matched:
            assert self.images==t.frame and frame_id(t)==self.tape['images'][t.frame], ('RGB or action',t.frame)
            self.images+=1

    def proposal(self,t,p):
        if self.matched:
            assert self.proposals==t.frame and object_id(p)==self.tape['proposals'][t.frame], ('native plan',t.frame)
            self.proposals+=1

    def __call__(self,t,job,frames,data,system,**fmt):
        at=perf_counter()
        assert 0<len(frames)<=8 and list(frames)==sorted(set(frames)) and 0<=min(frames)<=max(frames)<=t.frame
        req=dict(job=job,frame=t.frame,frames=frames,data=data)
        if self.matched:
            assert self.images==self.proposals==t.frame+1
            v=self.tape['requests'][self.request_count]
            assert all(v[k]==value for k,value in req.items()), ('cached input mismatch',t.frame,job)
            self.request_count+=1
            answer=v['answer']
            source='common'
        else:
            # Same monitor on two identical histories, including all prior actions and RGB.
            key=object_id([t.prefix.hexdigest(),req,system,fmt])
            if key not in self.shared:
                reply=self.online(t,job,frames,data,system,**fmt)
                self.shared[key]=deepcopy(reply['answer'])
                self.fresh+=1
                return reply
            answer=self.shared[key]
            source='same_inputs'
            self.hits+=1
        t.event('inference',**req,answer=answer,cached=source,elapsed=perf_counter()-at)
        return dict(frames=frames,data=data,answer=deepcopy(answer))

    def finish(self,t,prefix):
        assert self.matched and prefix==self.tape['prefix'], 'first alarm prefix differed'
        q=self.tape
        assert (self.request_count,self.images,self.proposals)==(len(q['requests']),len(q['images']),len(q['proposals']))
        reviews=[object_id({k:v for k,v in r.items() if k not in ('kind','seconds')}) for r in events(t.root) if r['kind']=='review']
        assert reviews==q['reviews'], ('pre-alarm supervision',t.frame)
        self.matched=False

    def audit(self):
        assert not self.matched
        return dict(calls=self.request_count,frames=self.images,proposals=self.proposals,
                    post_shared=self.hits,post_live=self.fresh)

class Mechanical(RecoveryEpisode):
    """Keep Episode.run, budget, external clock, expert STOP review and state resets identical to V2."""
    def __init__(self,root,world,expert,reader,config,arm):
        assert arm in ('B','C')
        self.arm=arm
        self.version='M192-fixed-retrace-'+arm
        super().__init__(root,world,expert,reader,None,config)

    def _monitor(self,restored=None):
        self.monitor=LiveMonitor(self.trace,self.world.instruction,self.local)
        self.local.observe(self.trace)
        self.control=self

    def lock(self,plan,reviews):
        return reviews[-1]

    def _predict(self,session,label):
        plan=super()._predict(session,label)
        if label=='native':self.local.proposal(self.trace,plan)
        return plan

    def _commit(self,actor,action,proposal_id):
        super()._commit(actor,action,proposal_id)
        self.local.observe(self.trace)

    def run(self):
        v=super().run()
        if self.local.matched:self.local.finish(self.trace,None)
        return v

    def _decide(self,plan,reviews,locked):
        from PIL import Image
        t=self.trace
        prefix=self._prefix(plan)
        if self.local.matched:self.local.finish(t,prefix)
        assert locked['end']==t.frame and locked['alarm'] and not locked['during_recovery']
        assert self.takeovers<self.cfg.max_interventions and t.left>0
        entered=perf_counter()
        when=t.frame
        self._boundary(when,'takeover')
        self.takeovers+=1
        t.event('takeover',frame=when,original_proposal=plan)
        policy=decision(t,history(self.monitor.memory),self.cfg.max_moves)
        t.event('physical_plan',frame=when,**policy)
        log=[]
        for a in policy['commands']:
            self._commit('external',a,None)
            log.append(dict(frame=t.frame,action=a))
            self.monitor.moved(a)
        h=t.frame
        assert t.left>=1 and h-when==len(log)<=self.cfg.max_moves
        ids=slots(self.arm,h)
        info=dict(instruction=self.world.instruction,history=ids)
        old=self.session
        frozen=old.fingerprint()
        # Same RNG isolation and fresh expert slot as the historical V2 probe.
        with self.expert.isolate():
            if ids:
                rgb=[]
                for i in ids:
                    with Image.open(t.image(i)) as pic:rgb.append((i,pic.convert('RGB')))
                new=WithHistory(self.expert,info['instruction'],h,rgb)
            else:
                new=self.expert.open(info['instruction'],[],t)
            try:
                selected=self._predict(new,self.arm)
                assert old.fingerprint()==frozen and selected['frames']==ids+[h]
            except BaseException:
                new.close()
                raise
        old.close()
        self.session=new
        self._boundary(h,'handoff')
        t.event('adopt',frame=h,option=self.arm,history=ids,discarded=plan['actions'],selected=selected)
        record=dict(version=self.version,observed_at=when,decided_at=when,effective_at=when,handoff_at=h,
          handoff_option=self.arm,option='E' if log else self.arm,next_actor='expert',
          evidence_end=h,moves=log,mechanical=policy,control_seconds=perf_counter()-entered,
          takeover_seconds=entered-t.start,proposal=plan['proposal_id'],prefix=prefix,discarded=plan['actions'],
          budget=500-when,expert_input=info,predicted_chunk=selected['actions'],release_prefix=t.prefix.hexdigest(),
          current_depth=__import__('hashlib').sha256(self.world.obs['depth'].tobytes()).hexdigest())
        self.decisions.append(record)
        t.event('decision',**record)
        return selected
