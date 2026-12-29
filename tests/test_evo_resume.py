"""Focused contracts for the frozen-judge handback. No neural network is loaded."""
from pathlib import Path
from contextlib import nullcontext
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core.evo_resume.agent import Resume
from core.evo_resume.choice import update,choose,fixed,feedback
from test_evo_continuation import World


class Example(World):
    def image(self):
        from PIL import Image
        return Image.new('RGB',(8,8),(len(self.moves)%256,0,0))


class Expert:
    name='frozen'
    isolate=staticmethod(nullcontext)
    def __init__(self):self.active=0
    def open(self,text,history,trace):
        self.active+=1
        assert self.active<=3
        owner=self
        class Session:
            def propose(self,obs,frame):
                return dict(instruction=text,actions=['stop' if frame>=48 else 'forward'],
                            frames=history+[frame],generated=True)
            def close(self):owner.active-=1
        return Session()


class Judge:
    tau=2.54
    def check(self,trace,seq,p,checks,job='monitor'):
        assert len(seq)==trace.frame and 'stop' not in p['actions']
        value=job=='monitor' and trace.frame==10
        checks.append(dict(score=4. if value else -1.,risk=4. if value else -1.,t=trace.frame))
        return value


class TestResume(unittest.TestCase):
    def test_update_is_reversible_and_feedback_excludes_unknown(self):
        pair=('changed',{'D':(0,'relapse',0),'H':(1,'steady',35),'P':(0,'unknown',35)})
        old=update({},[pair]*3)
        self.assertEqual(choose(old,'changed','ADPH'),'D')
        new=update(old,[pair])
        self.assertEqual(choose(new,'changed','ADPH'),'H')
        self.assertEqual(choose(new,'changed','AD'),'D')
        self.assertEqual(new['changed']['pairs']['P']['judged'],0)
        self.assertEqual(update({},[pair]*4,'local')['changed']['chosen'],'H')
        self.assertEqual(fixed([pair]*4),'H')
        counter=('changed',{'D':(1,'steady',0),'H':(0,'relapse',35)})
        self.assertEqual(choose(update(new,[counter]*5),'changed','ADPH'),'D')
        self.assertEqual(feedback([5,5],True,2.54),'unknown')
        self.assertEqual(feedback([0,1,2],False,2.54),'unknown')
        self.assertEqual(feedback([0,3,3,3],True,2.54),'relapse')

    def test_selected_trial_first_and_replay(self):
        def fake_history(expert,text,h,images):
            self.assertTrue(max(i for i,_ in images)<h)
            return expert.open(text,[i for i,_ in images],None)
        bank={'same':{'chosen':'H'}}
        with TemporaryDirectory() as d,patch('core.evo_resume.agent.WithHistory',fake_history),\
             patch('core.evo_resume.agent.visual_gap',return_value=1.),\
             patch('core.evo_resume.anchor.visual_gap',return_value=1.):
            e=Expert()
            result=Resume(Path(d),Example(),e,Judge()).run(bank,matched=True)
            self.assertEqual(list(result['outcomes']),['H','A','D','P'])
            self.assertEqual(result['anchor']['frame'],1)
            p,h=[result['outcomes'][a] for a in ('P','H')]
            self.assertEqual(h['actions'],p['actions'])
            self.assertEqual(h['moves'],33)
            self.assertEqual(h['slots'],[0]*8)
            self.assertEqual(h['feedback'],'steady')
            self.assertEqual(e.active,0)
            self.assertTrue((Path(d)/'lock.json').exists())

    def test_online_single_path_and_probe_reuse(self):
        with TemporaryDirectory() as d,patch('core.evo_resume.agent.visual_gap',return_value=1.),\
             patch('core.evo_resume.anchor.visual_gap',return_value=1.):
            r=Resume(Path(d),Example(),Expert(),Judge()).run({})
            self.assertEqual(list(r['outcomes']),['D'])
            self.assertEqual(r['outcomes']['D']['initial'],r['probe'])
            self.assertEqual(r['outcomes']['D']['extra_calls'],38)
            self.assertEqual(len(r['outcomes']['D']['checks']),4)


if __name__=='__main__':unittest.main()
