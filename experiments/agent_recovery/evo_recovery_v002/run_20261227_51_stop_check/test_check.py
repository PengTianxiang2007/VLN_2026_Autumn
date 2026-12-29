"""A deterministic world checks commitment order. No Habitat episode or navigation score is used."""
import unittest
from unittest.mock import patch
from contextlib import nullcontext
import tempfile
from pathlib import Path

import prepare
import checker
from policy import empty,decisions,feedback,decide,explore,pooled,update
from collect import cases,validate,hash_json
from core.evo_recovery import ACTIONS


class Pixels:
    def __init__(self,x):
        self.x=x

    def tobytes(self):
        return bytes(str(self.x),'utf8')


class World:
    instruction='Test the stop.'
    def __init__(self,maxsteps=500):
        self.max=maxsteps
        self.log=[]

    def reset(self):
        self.steps=[]
        self.done=False
        self.log.append('reset')

    def image(self):
        return Pixels(self.steps)

    @property
    def obs(self):return {'rgb':self.image()}

    def step(self,code):
        assert not self.done and type(code) is int and 0<=code<4
        q=ACTIONS[code]
        self.steps.append(q)
        self.log.append(q)
        self.done=len(self.steps)==self.max or q=='stop'

    def score(self):
        self.log.append('score')
        assert self.done
        y=int(len(self.steps)==4 and self.steps[-1]=='stop')
        return dict(episode_id='1',scene='s',success=y,spl=float(y))


class Session:
    def __init__(self,plans,indices=None,unparse=False):
        self.plans=list(plans)
        self.indices=indices or []
        self.broken=unparse
        self.pending=''

    def propose(self,obs,t):
        new=not self.pending
        if new:
            self.pending=self.plans.pop(0)
        cmds=[ACTIONS['SFLR'.index(k)] for k in self.pending]
        self.pending=self.pending[1:]
        src=('unparseable' if self.broken else 'native') if cmds[0]=='stop' else None
        return dict(actions=cmds,generated=new,frames=self.indices+[t],stop_source=src)

    def close(self):pass


class Factory:
    def __init__(self,native,probe,broken=False):
        self.original=native
        self.replacement=probe
        self.broken=broken

    def open(self,*args):
        return Session(self.original,unparse=self.broken)

    def isolate(self):return nullcontext()


def new_session(factory,text,t,data):
    assert t and len(data)==8
    return Session(factory.replacement,[i for i,_ in data])


class StopTests(unittest.TestCase):
    def setUp(self):
        self.patch1=patch.object(checker,'point',lambda w,d:{'prefix':d.hexdigest()})
        self.patch2=patch.object(checker,'WithHistory',new_session)
        self.patch1.start()
        self.patch2.start()
        self.addCleanup(self.patch1.stop)
        self.addCleanup(self.patch2.stop)

    def go(self,native=('FFS',),probe=('FS',),fit=False,flip=False,bank=None,broken=False):
        w=World()
        log=[]
        def commit(record):
            self.assertNotIn('score',w.log)
            self.assertNotIn('stop',w.log)
            self.assertNotIn('success',record)
            w.log.append('commit')
        def observe(event):
            self.assertEqual(w.log.count('score'),1)
            log.append(event)
        s=checker.run(w,Factory(native,probe,broken),bank or empty(),flip,commit,training=fit,send=observe)
        self.assertEqual(len(log),int(fit))
        self.assertEqual(w.log.count('score'),len(s['outcomes']))
        self.assertEqual(w.log.count('commit'),1)
        if not fit:validate(dict(eid='1',scene='s'),bank or empty(),s,'open')
        return w,s,log

    def test_feedback_only_selected(self):
        for invert in (False,True):
            w,s,log=self.go(fit=True,flip=invert)
            self.assertEqual(s['lock']['context'],'queued')
            self.assertEqual(list(s['outcomes']),['continue' if invert else 'stop'])
            self.assertEqual(log,[dict(context='queued',choice=s['lock']['choice'],success=int(invert))])
            self.assertEqual(w.log.count('reset'),1)
            if invert:
                self.assertEqual(checker.reference(w,s)['actions'],'FFS')

    def test_controls_only_after_commit(self):
        w,s,log=self.go()
        self.assertEqual(log,[])
        self.assertEqual(list(s['outcomes']),['stop','continue'])
        self.assertEqual(s['outcomes']['stop']['actions'],'FFS')
        self.assertEqual(s['outcomes']['continue']['actions'],'FFFS')
        self.assertEqual(w.log[:5],['reset','forward','forward','commit','stop'])
        b=empty()
        b['current']=dict(stop=[0,4],**{'continue':[2,3]})
        w,s,log=self.go(native=('FF','S'),bank=b)
        self.assertEqual(list(s['outcomes']),['continue','stop'])
        self.assertEqual(s['lock']['context'],'current')

    def test_skip(self):
        for plans,reason in [(('S',),'no_history'),(('F'*500,),'cap'),(('F'*499+'S',),'no_budget')]:
            w,s,log=self.go(native=plans,fit=True)
            self.assertEqual(s['lock']['reason'],reason)
            self.assertEqual(log,[None])
        w,s,log=self.go(broken=True)
        self.assertEqual(s['lock']['reason'],'unparseable')

    def test_agreement(self):
        w,s,log=self.go(probe=('S',),fit=True,flip=True)
        self.assertEqual(s['lock']['choice'],'stop')
        self.assertEqual(log,[None])
        self.assertEqual(s['calls'],2)

    def test_committee(self):
        b=empty()
        records=[dict(context='current',choice=c,success=int(c=='continue')) for c in ('stop','continue')]*2
        q=update(b,records)
        self.assertEqual(pooled(q),'continue')
        self.assertEqual(decisions(q),dict(current='continue',queued='stop'))
        self.assertEqual(b,empty())
        with self.assertRaises(ValueError):update(b,[dict(records[0],unexecuted=1)])
        self.assertEqual(decide(q,'current',False),'stop')
        self.assertEqual(decide(q,'current',True,True),'stop')
        self.assertEqual(decide(update(b,records[:2]),'current',True),'stop')

    def test_split(self):
        rows=cases('train')
        for block in range(4):
            g=[v for v in rows if int(v['block'])==block]
            self.assertEqual(len(g),95)
            n=sum(explore(block,r['scene'],r['eid']) for r in g)
            self.assertTrue(0<n<95)


if __name__=='__main__':unittest.main()
