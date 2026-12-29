"""One detector and a pointer into the original text shared by correction and handoff."""
from contextlib import ExitStack
import hashlib
from time import perf_counter
from core.evo_continuation.episode import Reentry,fork_trace,hash_json
from core.evo_continuation.reentry import letters
from core.evo_recovery.memory import Trace,save
from core.evo_handoff.stream import sample_before,WithHistory
from core.evo_handoff.recovery import visual_gap
from .memory import locate,anchor,feedback
from .choice import choose,DEFAULT


class Bridge(Reentry):
    def __init__(self,root,world,expert,reader):
        self.root,self.world,self.expert,self.reader=root,world,expert,reader
        self.trace=Trace(root,500,thumbnails=False)
        self.actions=[]
        self.expert_calls=0
        self.checks=[]
        self.return_state=None

    def _pause(self,n):
        while not self.world.done:
            plan=self._propose(n,self.trace,'native')
            if plan['generated']:
                s=self.reader.check(self.trace,self.world.instruction,'monitor')
                self.checks.append(s)
                if s['alarm']:return plan
            self._step(self.trace,self.actions,plan['actions'][0],'expert')
        return None

    def _restart(self,trace,command,cutoff,stack):
        if not cutoff:
            n,p=self._fresh(trace,command,stack)
            return n,p,[]
        from PIL import Image
        slots=sample_before(cutoff)
        frames=[]
        for i in slots:
            with Image.open(trace.image(i)) as img:frames.append((i,img.convert('RGB')))
        with self.expert.isolate():
            n=WithHistory(self.expert,command,trace.frame,frames)
            stack.callback(n.close)
            plan=self._propose(n,trace,'history')
            assert plan['frames']==slots+[trace.frame]
        return n,plan,slots

    def _finish(self,arm,stack,paused,rewind,command):
        trace=fork_trace(self.trace,arm)
        seq=list(self.actions)
        mark,calls=perf_counter(),self.expert_calls
        slots=[];gap=None
        old=self.world.instruction
        cutoff=trace.frame if arm=='W' else None
        if arm in ('P','H'):
            for move in rewind['actions']:self._step(trace,seq,move,'external')
            state=dict(prefix=trace.prefix.hexdigest(),remaining=trace.left,
                       depth=hashlib.sha256(self.world.obs['depth'].tobytes()).hexdigest())
            if self.return_state is not None:assert self.return_state==state
            self.return_state=state
            gap=visual_gap(trace,rewind['frame'],trace.frame)
            if arm=='H' and gap<=25.:cutoff=rewind['frame']
        if arm=='A':
            n,plan=paused
        else:
            n,plan,slots=self._restart(trace,old if arm=='D' else command,cutoff,stack)
        h=trace.frame
        initial=plan['actions'][:]
        used=plan['instruction']
        assert used==(old if arm in ('A','D') else command)
        events=[]
        moved=False
        while not self.world.done:
            move=plan['actions'][0]
            self._step(trace,seq,move,'expert')
            dt=trace.frame-h
            if dt<=16 and not moved and move=='forward':
                moved=visual_gap(trace,trace.frame-1,trace.frame)>=.5
            if self.world.done:break
            if dt in (4,8,12,16):
                events.append(self.reader.check(trace,old,'verify'))
            plan=self._propose(n,trace,'expert')
        elapsed=perf_counter()-mark
        label=feedback(self.checks[-1]['word'],events,moved)
        return dict(self.world.score(),actions=letters(seq),steps=len(seq),initial=initial,handback=h,command=used,
                    moves=h-self.trace.frame,extra_calls=self.expert_calls-calls,elapsed=elapsed,gap=gap,
                    slots=slots,checks=events,translated=moved,feedback=label,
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
                out=dict(self.world.score(),steps=t,moves=0,actions=letters(self.actions),command=text,
                         handback=None,checks=[],feedback='unknown',verify_seconds=0.,extra_calls=0,elapsed=0.)
                return dict(common,choice='A',context=None,available=['A'],anchor=None,aliases={},
                            prefix_seconds=perf_counter()-self.trace.start,outcomes={'A':out})
            start=perf_counter()
            word,command=locate(text,self.checks[-1]['sub'])
            assert word==self.checks[-1]['word']
            position=anchor(self.trace,self.actions,self.checks)
            context='cut' if command!=text else 'full'
            options=['A','C']
            if t:options.append('W')
            if position:options+=['P','H']
            if context=='cut':options.append('D')
            aliases={a:DEFAULT for a in ('W','P','H','D') if a not in options}
            selected=choose(bank,context,options)
            self.depth=hashlib.sha256(self.world.obs['depth'].tobytes()).hexdigest()
            lock=dict(common,context=context,anchor=position,command=command,word=word,available=options,
                      pending=pending['actions'],choice=selected,default=DEFAULT,aliases=aliases,
                      prefix_seconds=perf_counter()-self.trace.start,decision_seconds=perf_counter()-start)
            save(self.root/'lock.json',lock)
            order=[selected]+([a for a in options if a!=selected] if matched else [])
            outcomes={}
            for i,arm in enumerate(order):
                with self.expert.isolate(),ExitStack() as branch:
                    if i:self._restore()
                    outcomes[arm]=self._finish(arm,branch,(n,pending),position,command)
            return dict(lock,outcomes=outcomes,return_state=self.return_state)
