"""Frozen expert, one potential intervention. Matched diagnostic trials run only after commitment."""
from contextlib import ExitStack
import hashlib
from time import perf_counter

from core.evo_recovery import ACTIONS
from core.evo_recovery.memory import save
from core.evo_recovery.m192_memory import history
from core.evo_continuation.episode import Reentry,fork_trace,hash_json
from core.evo_continuation.reentry import letters
from .stream import Pausable
from .recovery import GroundedMonitor,assess,after_motion,verify,visual_gap
from .rules import ARMS,choose


class Handoff(Reentry):
    def __init__(self,root,world,expert,reader):
        super().__init__(root,world,expert,reader)
        self.monitor=GroundedMonitor(self.trace,world.instruction,reader)
        self.physical=None

    def _pause(self,n):
        while not self.world.done:
            plan=self._propose(n,self.trace,'native')
            alarms=self.monitor.check(plan)
            hist=history(self.monitor.memory)
            if alarms and (alarms[0]['stop'] or len(hist)<2 or not hist[-2]['alarm']):
                event=assess(self.ask,self.trace,self.monitor.memory,self.actions,plan)
                if event is not None:return plan,event
            self._step(self.trace,self.actions,plan['actions'][0],'expert')
        return None,None

    def _rebuild(self,stack,expected):
        """Recover a second native session only for the ablation, never for the deployed arm."""
        self.world.reset()
        session=Pausable(self.expert,self.world.instruction)
        stack.callback(session.close)
        h=hashlib.sha256()
        h.update(bytes([255]))
        h.update(self.world.image().tobytes())
        for i,a in enumerate(self.actions):
            proposal=session.propose(self.world.obs,i)
            if proposal['actions'][0]!=a:raise RuntimeError('Native replay diverged')
            idx=ACTIONS.index(a)
            self.world.step(idx)
            h.update(bytes([idx]))
            h.update(self.world.image().tobytes())
        plan=session.propose(self.world.obs,len(self.actions))
        if (plan['actions']!=expected['actions'] or h.digest()!=self.trace.prefix.digest()
                or self.depth!=hashlib.sha256(self.world.obs['depth'].tobytes()).hexdigest()):
            raise RuntimeError('Interrupted session mismatched prefix')
        return session,plan

    def _move(self,trace,seq,event):
        for act in event['back']:self._step(trace,seq,act,'external')
        gap=visual_gap(trace,event['anchor'],trace.frame)
        # Avoid a guessed branch turn after odometry drifts away from the recalled view.
        if gap<=25.:
            for act in event['steer']:self._step(trace,seq,act,'external')
        fingerprint=dict(prefix=trace.prefix.hexdigest(),depth=hashlib.sha256(
            self.world.obs['depth'].tobytes()).hexdigest(),remaining=trace.left)
        if self.physical is not None and self.physical!=fingerprint:
            raise RuntimeError('Physical trajectories differ')
        self.physical=fingerprint
        assert 1<=trace.frame-event['frame']<=64 and trace.left>0
        return gap

    def _finish(self,arm,event,paused,stack):
        local=fork_trace(self.trace,arm)
        seq=list(self.actions)
        mark=perf_counter()
        calls=self.expert_calls
        offset=None
        if arm in ('T','K'):offset=self._move(local,seq,event)
        if arm in ('A','K'):
            n,plan=paused
            if arm=='K' and plan['actions'][0]=='stop':
                n.discard()
                plan=self._propose(n,local,'refresh')
                assert plan['generated']
        else:
            command=event['text'] if arm=='C' else after_motion(
                self.ask,local,self.monitor.memory['progress'],event,seq)
            n,plan=self._fresh(local,command,stack)
        h=local.frame
        initial=plan['actions'][:]
        cmd=plan['instruction']
        while not self.world.done:
            self._step(local,seq,plan['actions'][0],'expert')
            if not self.world.done:plan=self._propose(n,local,'expert')
        seconds=perf_counter()-mark
        decision=verify(self.ask,local,self.world.instruction,event,h,seq)
        return dict(self.world.score(),local=decision['label'],judge=decision,handback=h,
                    moves=h-event['frame'],steps=len(seq),actions=letters(seq),command=cmd,
                    initial=initial,seconds=seconds,extra_expert_calls=self.expert_calls-calls,
                    visual_gap=offset,boundary_trim=getattr(n,'boundary_trim',0),
                    jobs=[name for name,_ in local.calls])

    def run(self,memory,matched=True):
        self.world.reset()
        self.trace.observe(self.world.image())
        with ExitStack() as live:
            session=Pausable(self.expert,self.world.instruction)
            live.callback(session.close)
            plan,event=self._pause(session)
            self.monitor.close()
            common=dict(seed=self.world.seed,budget=500,expert=self.expert.name,instruction=self.world.instruction,
                        prefix=self.trace.prefix.hexdigest(),monitor_digest=hash_json(self.monitor.memory),
                        policy_digest=hash_json(memory),steps=len(self.actions),prefix_actions=letters(self.actions),
                        alerts=sum(r['alarm'] for r in history(self.monitor.memory)),calls=self.expert_calls,
                        jobs=[j for j,_ in self.trace.calls])
            if event is None:
                result=dict(self.world.score(),local='none',steps=len(self.actions),actions=letters(self.actions),
                            moves=0,handback=None,jobs=[])
                return dict(common,context=None,choice='A',default='A',available=['A'],outcomes={'A':result})
            kind='stop' if plan['actions'][0]=='stop' else 'route'
            context=kind+(':return' if event['back'] else ':local')
            available=list(ARMS if event['back'] or event['steer'] else ARMS[:2])
            chosen=choose(context,available,memory)
            lock=dict(common,first=event,context=context,available=available,choice=chosen,
                      default=choose(context,available,{}),pending=plan['actions'],
                      prefix_seconds=perf_counter()-self.trace.start)
            save(self.root/'lock.json',lock)
            self.depth=hashlib.sha256(self.world.obs['depth'].tobytes()).hexdigest()
            order=[chosen]+([k for k in available if k!=chosen] if matched else [])
            used=False
            outcomes={}
            for i,label in enumerate(order):
                with self.expert.isolate(),ExitStack() as stack:
                    if label in ('A','K') and used:
                        paused=self._rebuild(stack,plan)
                    else:
                        if i:self._restore()
                        paused=(session,plan)
                    outcomes[label]=self._finish(label,event,paused,stack)
                    if label in ('A','K'):
                        used=True
                        live.close()
            return dict(lock,outcomes=outcomes,motion=self.physical)
