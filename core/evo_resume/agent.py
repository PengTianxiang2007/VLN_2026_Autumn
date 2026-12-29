"""Single-alarm recovery. Only the experimental harness requests unselected trials."""
from contextlib import ExitStack
import hashlib
from time import perf_counter

from core.evo_continuation.episode import Reentry,fork_trace,hash_json
from core.evo_continuation.reentry import letters
from core.evo_recovery.memory import Trace,save
from core.evo_handoff.recovery import visual_gap
from core.evo_handoff.stream import sample_before,WithHistory
from .anchor import select
from .choice import choose,feedback,ARMS,DEFAULT


class Resume(Reentry):
    def __init__(self,root,world,expert,reader):
        self.root,self.world,self.expert,self.reader=root,world,expert,reader
        self.trace=Trace(root,500,thumbnails=False)
        self.actions=[]
        self.expert_calls=0
        self.checks=[]
        self.return_state=None

    def _pause(self,session):
        while not self.world.done:
            p=self._propose(session,self.trace,'native')
            if p['generated'] and 'stop' not in p['actions']:
                if self.reader.check(self.trace,self.actions,p,self.checks):return p
            self._step(self.trace,self.actions,p['actions'][0],'expert')
        return None

    def _back(self,trace,seq,anchor,history,stack):
        from PIL import Image
        for a in anchor['actions']:self._step(trace,seq,a,'external')
        state=dict(prefix=trace.prefix.hexdigest(),remaining=trace.left,
                   depth=hashlib.sha256(self.world.obs['depth'].tobytes()).hexdigest())
        if self.return_state is not None:assert state==self.return_state
        self.return_state=state
        b=anchor['frame']
        gap=visual_gap(trace,b,trace.frame)
        if not history or gap>25.:
            n,plan=self._fresh(trace,self.world.instruction,stack)
            return n,plan,gap,[]
        slots=sample_before(b)
        images=[]
        for i in slots:
            with Image.open(trace.image(i)) as img:images.append((i,img.convert('RGB')))
        with self.expert.isolate():
            n=WithHistory(self.expert,self.world.instruction,trace.frame,images)
            stack.callback(n.close)
            plan=self._propose(n,trace,'history')
            assert plan['frames']==slots+[trace.frame]
        return n,plan,gap,slots

    def _after(self,label,paused,anchor,stack):
        trace=fork_trace(self.trace,label)
        actions=self.actions[:]
        clock=perf_counter()
        calls=self.expert_calls
        gap=None
        slots=[]
        if label in ('P','H'):
            n,plan,gap,slots=self._back(trace,actions,anchor,label=='H',stack)
        else:n,plan=paused[label]
        initial=plan['actions'][:]
        h=trace.frame
        evidence=[]
        moved=False
        while not self.world.done:
            a=plan['actions'][0]
            self._step(trace,actions,a,'expert')
            delta=trace.frame-h
            if not moved and delta<=16 and a=='forward':
                moved=visual_gap(trace,trace.frame-1,trace.frame)>=.5
            if self.world.done:break
            plan=self._propose(n,trace,'expert')
            if delta<=16 and len(evidence)<4 and plan['generated'] and 'stop' not in plan['actions']:
                self.reader.check(trace,actions,plan,evidence,'verify')
        measurement=feedback([r['score'] for r in evidence],moved,self.reader.tau)
        return dict(self.world.score(),actions=letters(actions),steps=len(actions),initial=initial,handback=h,
                    moves=h-self.trace.frame,extra_calls=self.expert_calls-calls,elapsed=perf_counter()-clock,
                    gap=gap,slots=slots,checks=evidence,translated=moved,feedback=measurement,
                    verify_seconds=sum(sec for _,sec in trace.calls))

    def run(self,bank,*,matched=False):
        self.world.reset()
        self.trace.observe(self.world.image())
        text=self.world.instruction
        with ExitStack() as live:
            n=self.expert.open(text,[],None)
            live.callback(n.close)
            pending=self._pause(n)
            t=self.trace.frame
            common=dict(seed=self.world.seed,budget=500,expert=self.expert.name,instruction=text,
                       steps=t,prefix_actions=letters(self.actions),prefix=self.trace.prefix.hexdigest(),
                       checks=self.checks,calls=self.expert_calls,policy_digest=hash_json(bank),
                       monitor_seconds=sum(sec for _,sec in self.trace.calls))
            if pending is None:
                q=dict(self.world.score(),actions=letters(self.actions),steps=t,moves=0,handback=None,
                       feedback='unknown',checks=[],verify_seconds=0,extra_calls=0,elapsed=0.)
                return dict(common,choice='A',available=['A'],context=None,anchor=None,
                            prefix_seconds=perf_counter()-self.trace.start,outcomes={'A':q})
            mark=perf_counter()
            b=select(self.trace,self.actions,self.checks)
            probe,p=self._fresh(self.trace,text,live)
            assert p['generated']
            ctx='same' if p['actions'][0]==pending['actions'][0] else 'changed'
            options=list(ARMS if b else ARMS[:2])
            selected=choose(bank,ctx,options)
            assert selected in options and common['calls']+1==self.expert_calls
            self.depth=hashlib.sha256(self.world.obs['depth'].tobytes()).hexdigest()
            lock=dict(common,context=ctx,available=options,choice=selected,default=DEFAULT,
                      anchor=b,probe=p['actions'],pending=pending['actions'],
                      prefix_seconds=perf_counter()-self.trace.start,decision_seconds=perf_counter()-mark)
            save(self.root/'lock.json',lock)
            paused={'A':(n,pending),'D':(probe,p)}
            order=[selected]+([a for a in options if a!=selected] if matched else [])
            outcomes={}
            for i,arm in enumerate(order):
                with self.expert.isolate(),ExitStack() as branch:
                    if i:self._restore()
                    outcomes[arm]=self._after(arm,paused,b,branch)
            return dict(lock,outcomes=outcomes,return_state=self.return_state)
