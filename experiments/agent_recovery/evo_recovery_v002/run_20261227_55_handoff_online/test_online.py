"""Offline contracts. Use clock-coded pixels and a deterministic toy navigator."""
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from pathlib import Path
import sys
from unittest import TestCase,main
from unittest.mock import patch
from deploy import (ROOT,ARMS,Controls,hash_json,check,resolve,run_one,read,sample_before)
from core.evo_recovery_nav import EvoRecoveryNav
from core.evo_turnback.choice import empty
from core.evo_turnback.controller import Turnback
from core.evo_turnback.arc import empty as zeros
from score_online import agreement,primary
sys.path.insert(0,str(ROOT/'tests'))
from test_evo_resume import Example,Expert


class Frozen(Expert):
    name='streamvln'


class Alerts:
    tau=2.54
    def __init__(self,t):self.t=t
    def check(self,trace,seq,p,checks,job='monitor'):
        assert len(seq)==trace.frame and job=='monitor' and 'stop' not in p['actions']
        flag=trace.frame==self.t
        checks.append(dict(t=trace.frame,risk=5 if flag else -1,score=17 if flag else -1,
                           alarm=flag,frames=[trace.frame]))
        return flag


def weights(warm):
    bank=empty()
    if warm:
        for s in bank:bank[s]={'original':[0,2],'history':[2,2]}
    return bank


class Online(TestCase):
    def test_selected_first_and_replayed_inputs(self):
        for warm in (True,False):
            received=[]
            def history(exp,text,h,images):
                indices=[a for a,_ in images]
                received.append([im.getpixel((0,0))[0] for _,im in images])
                return exp.open(text,indices,None)
            with TemporaryDirectory() as tmp,patch('core.evo_handback.WithHistory',history),patch(
                    'core.evo_resume.anchor.visual_gap',return_value=1.):
                folder=Path(tmp)
                expert=Frozen()
                env=Example()
                c=Controls(folder,env,expert,Alerts(10))
                bank=weights(warm)
                def commit(q):
                    self.assertEqual(len(env.moves),37)
                    self.assertFalse(received)
                    self.assertEqual(q['arm'],'history' if warm else 'original')
                s=c.run(bank,commit=commit)
                self.assertEqual(len(received),int(warm))
                self.assertEqual(expert.active,0)
                self.assertEqual(s['live']['moves'],27)
                self.assertEqual(s['b'],1)
                self.assertEqual(len(list((folder/'rgb').glob('*.png'))),11)
                s.update(eid='123',policy=hash_json(bank),controls=c.replay_controls(s,bank))
                check(s,bank)
                self.assertEqual(received,[sample_before(37),[37]*8])
                self.assertEqual(resolve(s,'repeat')['source_frames'],[37]*8)
                self.assertEqual(resolve(s,'history')['source_frames'],sample_before(37))
                self.assertEqual(resolve(s,'original')['source_frames'],[])
                self.assertEqual(len(list((folder/'rgb').glob('*.png'))),11)
                self.assertEqual(expert.active,0)
                self.assertEqual(len({resolve(s,a)['start_hash'] for a in ARMS}),1)

    def test_same_intervention_as_fixed_turn(self):
        def history(exp,text,h,images):return exp.open(text,[i for i,_ in images],None)
        with TemporaryDirectory() as tmp,patch('core.evo_handback.WithHistory',history),patch(
                'core.evo_turnback.controller.WithHistory',history),patch('core.evo_resume.anchor.visual_gap',return_value=1.):
            folder=Path(tmp)
            new=EvoRecoveryNav(folder/'new',Example(),Frozen(),Alerts(10)).run(weights(True))
            other=Turnback(folder/'old',Example(),Frozen(),Alerts(10)).run(zeros(),controls={'ninety':90})
            new['eid']=other['eid']='123'
            self.assertTrue(agreement(new,other)['aligned'])
            self.assertNotEqual(new['live']['slots'],other['outcomes']['ninety']['slots'])

    def test_only_in_place_or_no_alert(self):
        for t in (0,None):
            with TemporaryDirectory() as tmp:
                p=Path(tmp)
                x=SimpleNamespace(gpu=0,seal='test')
                run_one(lambda e:Example(),Frozen(),Alerts(t),weights(True),'open','123',p,x)
                s=read(p/'scored.json')
                self.assertFalse(s['controls'])
                self.assertEqual((p/'commit.json').exists(),t is not None)
                self.assertEqual(s['live']['selected'],'native' if t is None else 'original')
                self.assertEqual(s['live']['actions'],'F'*48+'S')
                self.assertTrue((p/s['archive']).is_file())

    def test_holm(self):
        records=[]
        for i in range(6):
            r=dict(scene=str(i),eid=str(i),seed=100,live=1,live_spl=.4)
            for a in ('native','manual',*ARMS):r.update({a:0,a+'_spl':0.})
            records.append(r)
        q=primary(records)
        self.assertEqual(len(q),5)
        self.assertEqual(q['manual']['p_scene_holm'],5/32)


if __name__=='__main__':main()
