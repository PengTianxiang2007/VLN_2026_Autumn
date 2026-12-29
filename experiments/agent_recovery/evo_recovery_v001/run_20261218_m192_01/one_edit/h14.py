"""First-review disagreement: recheck the same evidence before releasing the queue."""
from copy import copy
from h13 import base
from generate import commands,PROMPT,SCHEMA

def eligible(answer,frames,options):
    return (answer['choice']=='A' and answer['valid'] and answer['evidence'] in frames
            and 'C' in options)

class RecoveryEpisode(base.RecoveryEpisode):
    version='M192-H14'
    def run(self,*args,**kwargs):
        # Episode.run keeps a local reference. Isolate the budget before entering it.
        self.cfg=copy(self.cfg)
        return super().run(*args,**kwargs)

    def _monitor(self,restored=None):
        super()._monitor(restored)
        self.first_review=None
        self.reconsider=False
        self.control.ask=self._record

    def _record(self,t,job,frames,data,system,**fmt):
        result=self.local(t,job,frames,data,system,**fmt)
        if job=='review' and self.first_review is None:
            self.first_review=(t.frame,frames,data)
        if job=='choose' and self.first_review and t.frame==self.first_review[0]:
            self.reconsider=eligible(result['answer'],frames,data['options'])
        return result

    def _select(self,plan,reviews,target,moves,draft,forced):
        choice,candidate=super()._select(plan,reviews,target,moves,draft,forced)
        if not self.reconsider or moves or choice!='A':
            return choice,candidate
        self.reconsider=False
        _,frames,data=self.first_review
        answer=self.local(self.trace,'recheck',frames,data,PROMPT,schema=SCHEMA,
                          fixed_spacing=True)['answer']
        command=commands(data,frames,answer).get('H11')
        if not command:
            return choice,candidate
        self.trace.event('arbitration',frame=self.trace.frame,goal=answer['goal'],
                         evidence=answer['evidence'],command=command)
        draft['options']['C']=dict(instruction=command,history=[])
        self.cfg.max_interventions=1
        return super()._select(plan,reviews,target,moves,draft,'C')

if __name__=='__main__':
    from scripts.run_m192_recovery import main
    main(None,RecoveryEpisode)
