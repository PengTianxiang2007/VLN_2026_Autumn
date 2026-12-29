"""Causal execution first, optional matched branches second. No action after a committed STOP."""
from contextlib import ExitStack
from copy import copy
import hashlib
import json
import os
from time import perf_counter

from core.evo_recovery import ACTIONS
from core.evo_recovery.memory import Trace, save
from core.evo_recovery.m192_memory import history
from core.evo_recovery.m192_online import LiveMonitor
from .evolution import choose
from .reentry import assess, compatible, correction, letters, verify


def hash_json(item):
    return hashlib.sha256(json.dumps(item,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def fork_trace(base,label):
    """Use hard links only inside the local, private episode directory."""
    child=Trace(base.root/label,base.budget,thumbnails=False)
    child.rows=list(base.rows)
    child.prefix=base.prefix.copy()
    for i in range(base.frame+1):
        os.link(base.image(i),child.image(i))
    return child


class Reentry:
    def __init__(self,root,world,expert,reader):
        self.root,self.world,self.expert,self.ask=root,world,expert,reader
        self.trace=Trace(root,500,thumbnails=False)
        self.monitor=LiveMonitor(self.trace,world.instruction,reader)
        self.actions=[]
        self.expert_calls=0

    def _propose(self,session,trace,kind):
        plan=session.propose(self.world.obs,trace.frame)
        self.expert_calls+=int(plan['generated'])
        trace.event('proposal',frame=trace.frame,role=kind,plan=plan)
        return plan

    def _fresh(self,trace,command,stack):
        with self.expert.isolate():
            fresh=self.expert.open(command,[],trace)
            stack.callback(fresh.close)
            return fresh,self._propose(fresh,trace,'probe')

    def _step(self,trace,actions,action,who):
        if self.world.done or trace.left<1 or (who=='external' and action=='stop'):
            raise ValueError('Illegal action')
        self.world.step(ACTIONS.index(action))
        trace.observe(self.world.image(),who,ACTIONS.index(action))
        actions.append(action)

    def _restore(self):
        # Only diagnostic branches use replay. Recreate the real action prefix, without teleporting.
        with self.expert.isolate():
            self.world.reset()
            h=hashlib.sha256()
            h.update(bytes([255]))
            h.update(self.world.image().tobytes())
            for move in self.actions:
                a=ACTIONS.index(move)
                self.world.step(a)
                h.update(bytes([a]))
                h.update(self.world.image().tobytes())
            if (h.digest()!=self.trace.prefix.digest() or self.world.done
                    or self.trace.left!=500-len(self.actions)
                    or self.depth!=hashlib.sha256(self.world.obs['depth'].tobytes()).hexdigest()):
                raise RuntimeError('Branch prefix drift')

    def _alert(self,session):
        while not self.world.done:
            plan=self._propose(session,self.trace,'native')
            alarms=self.monitor.check(plan)
            hist=history(self.monitor.memory)
            if alarms and (alarms[0]['stop'] or len(hist)<2 or not hist[-2]['alarm']):
                first=assess(self.ask,self.trace,self.monitor.memory,self.actions)
                if first:
                    return plan,first
            self._step(self.trace,self.actions,plan['actions'][0],'expert')
        return None,None

    def _physical(self,trace,actions,first,stack):
        draft=first
        for _ in range(2):
            allowance=min(12-(trace.frame-first['frame']),trace.left-1)
            moves=correction(draft,allowance)
            if not moves: break
            for move in moves:
                self._step(trace,actions,move,'external')
            current=assess(self.ask,trace,self.monitor.memory,actions,first)
            if not current:
                # No evidence for another move. Preserve the original uncompleted tail.
                tail=self.monitor.memory['progress']['goals'][first['next']-1:]
                return self._fresh(trace,' '.join(tail),stack)
            draft=current
            candidate=self._fresh(trace,current['text'],stack)
            if compatible(draft['intent'],candidate[1]) or trace.left<=1 or trace.frame-first['frame']>=12:
                return candidate
            if _==0 and draft['intent']!='S':
                stack.close()  # The physical branch owns only this rejected probe.
        return candidate

    def _branch(self,label,first,original,edited):
        trace=fork_trace(self.trace,label)
        actions=list(self.actions)
        start=perf_counter()
        before=self.expert_calls
        with ExitStack() as stack:
            if label=='E':
                session,plan=self._physical(trace,actions,first,stack)
            else:
                session,plan=original if label=='A' else edited
            h=trace.frame
            cmd=plan['instruction']
            initial=plan['actions'][:]
            while not self.world.done:
                self._step(trace,actions,plan['actions'][0],'expert')
                if not self.world.done:
                    plan=self._propose(session,trace,'expert')
        seconds=perf_counter()-start
        # No target, pose or metric is derived from the environment for this verifier.
        evidence=verify(self.ask,trace,self.world.instruction,first,h,actions)
        return dict(self.world.score(),local=evidence['label'],judge=evidence,handback=h,moves=h-first['frame'],
                    command=cmd,initial=initial,steps=len(actions),actions=letters(actions),seconds=seconds,
                    extra_expert_calls=self.expert_calls-before,jobs=[name for name,_ in trace.calls])

    def run(self,memory,development):
        """No validation-time update. The selected branch always acts first, in the live world."""
        self.world.reset()
        self.trace.observe(self.world.image())
        with ExitStack() as stack:
            native=self.expert.open(self.world.instruction,[],self.trace)
            stack.callback(native.close)
            plan,first=self._alert(native)
            self.monitor.close()
            common=dict(seed=self.world.seed,budget=500,expert=self.expert.name,
                        instruction=self.world.instruction,prefix=self.trace.prefix.hexdigest(),
                        monitor_digest=hash_json(self.monitor.memory),policy_digest=hash_json(memory),
                        steps=len(self.actions),prefix_actions=letters(self.actions),
                        alerts=sum(r['alarm'] for r in history(self.monitor.memory)))
            if first is None:
                score=dict(self.world.score(),steps=len(self.actions),actions=letters(self.actions),
                           local='none',moves=0,handback=None,jobs=[])
                return dict(common,choice='A',default='A',context=None,outcomes={'A':score},
                            calls=self.expert_calls,jobs=[j for j,_ in self.trace.calls])
            fingerprint=native.fingerprint()
            edited=self._fresh(self.trace,first['text'],stack)
            if native.fingerprint()!=fingerprint: raise RuntimeError('Probe altered native state')
            intent=first['intent']
            match=compatible(intent,edited[1])
            context=('stop' if plan['actions'][0]=='stop' else 'route')+(':'+'match' if match else ':mismatch')
            allowed=['A','C']
            if correction(first,self.trace.left-1): allowed.append('E')
            default=choose(context,allowed,{})
            selected=choose(context,allowed,memory)
            # Both policies are committed before any continuation, grade or online feedback.
            lock=dict(first=first,context=context,choice=selected,default=default,available=allowed,
                      pending=plan['actions'],preview=edited[1]['actions'],calls=self.expert_calls,
                      jobs=[j for j,_ in self.trace.calls],prefix_seconds=perf_counter()-self.trace.start)
            save(self.root/'lock.json',dict(common,**lock))
            self.depth=hashlib.sha256(self.world.obs['depth'].tobytes()).hexdigest()
            order=list(dict.fromkeys([selected]+(allowed if development else [default])))
            outcomes={}
            for i,label in enumerate(order):
                if i: self._restore()
                with self.expert.isolate():
                    outcomes[label]=self._branch(label,first,(native,plan),edited)
            return dict(common,**lock,outcomes=outcomes)
