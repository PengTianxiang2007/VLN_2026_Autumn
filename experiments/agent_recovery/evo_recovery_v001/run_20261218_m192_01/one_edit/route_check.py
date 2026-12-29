"""Exercise H15 routing with recorded M192 responses and proposal blocks. No scores."""
import h15,sys,json
from h13 import HERE,base
from types import SimpleNamespace
sys.path.insert(0,str(HERE.parent))
from pairs import events,read,OUT
from arbitrate import changed,eligible
from contextlib import nullcontext

class Slot:
    def fingerprint(self):return 0
    def close(self):pass

class Router(h15.RecoveryEpisode):
    def _predict(self,session,label):
        return self.proposals[label].pop(0)

def check(f):
    info=read(f)
    pair=info['expert'],info['episode']
    folder=OUT/('h9-full-'+pair[0])/('episode-'+pair[1])
    ev=events(folder)
    end=info['frame']
    m=object.__new__(Router)
    m.trace=t=SimpleNamespace(frame=0,rows=[],event=lambda *a,**kw:None)
    m.world=SimpleNamespace(instruction=info['reply']['data']['original'])
    m.expert=SimpleNamespace(options=('B','C','D') if pair[0]=='asenavln' else ('B','C'),
        open=lambda *args:Slot(),isolate=nullcontext)
    m.cfg=SimpleNamespace(max_moves=24,max_interventions=3)
    m.session=Slot()
    checks=[]
    def ask(t,job,frames,data,system,**fmt):
        if job=='recheck':
            checks.append(job)
            event=info['reply']
        else:
            event=next(x for x in ev if x.get('job')==job and x['frame']==t.frame)
        assert (event['data'],event['frames'])==(data,frames)
        return event
    m.local=ask
    m._monitor()
    for e in ev:
        if e.get('frame',0)>end:break
        if e['kind']=='observation':
            t.frame=e['frame'];t.rows.append(e);t.left=e['budget']
        if e['kind']!='proposal' or e['option']!='native':continue
        p=e['plan']
        reviews=m.monitor.check(p)
        if not reviews:continue
        lock=m.control.lock(p,reviews)
        if t.frame!=end:assert lock['release'];continue
        if lock['release']:break
        draft=m.control.draft(p,reviews,lock['target'],[])
        m.proposals={x['option']:[x['plan']] for x in ev if x['kind']=='proposal' and x['option']!='native' and x['frame']==end}
        if pair in changed:
            branch=OUT/'one_edit'/pair[0]/('episode-'+pair[1])/'H11'
            m.proposals['C'].append(next(x['plan']for x in events(branch) if x['kind']=='proposal' and x['option']=='C'))
        choice,plan=m._select(p,reviews,lock['target'],[],draft,None)
        if pair in changed:
            assert choice=='C' and plan['instruction']==info['choices']['H11'] and m.cfg.max_interventions==1
        break
    assert len(checks)==int(pair in eligible)
if __name__=='__main__':
    files=list((OUT/'one_edit').glob('*-*.json'))
    for file in files:check(file)
    print(len(files),'first reviews matched')
