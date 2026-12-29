"""A single intervention, then autonomous frozen navigation to the end of the episode."""
from contextlib import ExitStack
import hashlib
from time import perf_counter

from core.evo_recovery.memory import save
from core.evo_recovery import ACTIONS
from core.evo_continuation.episode import fork_trace,hash_json
from core.evo_continuation.reentry import letters
from core.evo_handoff.stream import WithHistory,sample_before
from core.evo_resume.agent import Resume
from core.evo_resume.anchor import select
from .arc import threshold,stop_turn,experience


def action(whole,rule):
    if rule=='native':return 'A'
    if not whole or rule=='clear':return 'D'
    if rule=='arrival':return whole.rstrip('LR')
    return stop_turn(whole,rule)


class Turnback(Resume):
    """Use the frozen detector up to the first intervention only."""

    def _execute(self,key,plan,paused,b,stack):
        from PIL import Image
        start=perf_counter()
        trace=fork_trace(self.trace,key)
        seq=self.actions[:]
        text=self.world.instruction
        slots=[]
        if plan=='A':
            session,p=paused
        elif plan=='D':
            session,p=self._fresh(trace,text,stack)
        else:
            assert b is not None and 'F' in plan and set(plan)<=set('LRF')
            for a in plan:self._step(trace,seq,ACTIONS['SFLR'.index(a)],'external')
            assert trace.left>0
            slots=sample_before(b)
            memory=[]
            for i in slots:
                with Image.open(trace.image(i)) as im:memory.append((i,im.convert('RGB')))
            with self.expert.isolate():
                session=WithHistory(self.expert,text,trace.frame,memory)
                stack.callback(session.close)
                p=self._propose(session,trace,'return')
                assert p['generated'] and p['frames']==slots+[trace.frame]
        h=trace.frame
        origin=trace.prefix.hexdigest()
        first=p['actions'][:]
        while not self.world.done:
            self._step(trace,seq,p['actions'][0],'expert')
            if not self.world.done:p=self._propose(session,trace,'expert')
        q=self.world.score()
        q.update(actions=letters(seq),moves=h-self.trace.frame,handback=h,steps=len(seq),
                 slots=slots,initial=first,start_hash=origin,elapsed=perf_counter()-start)
        assert q['actions'].startswith(letters(self.actions)+(plan if q['moves'] else ''))
        return q

    def run(self,scores,*,controls=None,commit=None):
        # No controls in training or deployment. Only held-out diagnostics request any.
        self.world.reset()
        self.trace.observe(self.world.image())
        text=self.world.instruction
        angle=threshold(scores)
        with ExitStack() as live:
            n=self.expert.open(text,[],None)
            live.callback(n.close)
            pending=self._pause(n)
            start=perf_counter()
            t=self.trace.frame
            common=dict(seed=self.world.seed,budget=500,expert=self.expert.name,instruction=text,
                t=t,prefix_actions=letters(self.actions),prefix=self.trace.prefix.hexdigest(),checks=self.checks,
                monitor_seconds=sum(d for _,d in self.trace.calls),angle=angle,policy=hash_json(scores),
                prefix_seconds=start-self.trace.start,alarm=pending is not None)
            if pending is None:
                q=dict(self.world.score(),actions=letters(self.actions),steps=t,moves=0,
                       handback=None,slots=[],elapsed=0.)
                return dict(common,b=None,rewind='',plan='A',outcomes={'live':q},
                    aliases={k:'live' for k in controls or {}},decision_seconds=0.,expert_calls=self.expert_calls)
            anchor=select(self.trace,self.actions,self.checks)
            b=anchor['frame'] if anchor else None
            whole=letters(anchor['actions']) if anchor else ''
            chosen=action(whole,angle)
            lock=dict(common,b=b,rewind=whole,plan=chosen,pending=pending['actions'])
            self.depth=hashlib.sha256(self.world.obs['depth'].tobytes()).hexdigest()
            save(self.root/'lock.json',lock)
            if commit:commit(dict(t=t,b=b,prefix=common['prefix'],whole=whole,plan=chosen,policy=common['policy']))
            decision=perf_counter()-start
            results,aliases,done={},{},{}
            for i,(key,rule) in enumerate([('live',angle)]+list((controls or {}).items())):
                cmd=action(whole,rule)
                if i==0:assert cmd==chosen
                if cmd in done:
                    aliases[key]=done[cmd]
                    continue
                done[cmd]=key
                before=self.expert_calls
                with self.expert.isolate(),ExitStack() as branch:
                    if i:self._restore()
                    q=self._execute(key,cmd,(n,pending),b,branch)
                    q.update(plan=cmd,calls=self.expert_calls-before)
                    results[key]=q
            return dict(lock,outcomes=results,aliases=aliases,decision_seconds=decision,expert_calls=self.expert_calls)


def feedback(row):
    """This is the entire training observation. Neither score nor trajectory ID is exposed."""
    if row['b'] is None:return None
    q=row['outcomes']['live']
    after=q['actions'][q['handback']:q['handback']+32]
    return dict(correction=row['plan'],after=after)
