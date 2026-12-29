"""Small CPU fixtures for sub-instruction matching, physical control, and credit assignment."""
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core.evo_bridge.memory import locate,feedback
from core.evo_bridge.choice import choose,update
from core.evo_bridge.agent import Bridge
from test_evo_resume import Expert,Example


class Reader:
    def check(self,trace,instruction,job):
        t=trace.frame
        if job=='monitor':
            return dict(t=t,alarm=t==10,word=0 if t<4 else 3,sub='Leave the room.' if t<4 else 'Stop by the plant.')
        return dict(t=t,alarm=False,word=5,sub='the plant.')


def mock_history(expert,text,t,frames):
    assert len(frames)==8 and max(i for i,_ in frames)<t
    return expert.open(text,[i for i,_ in frames],None)


class TestBridge(unittest.TestCase):
    def test_alignment_and_no_guessing(self):
        text='Turn left; go down. Turn LEFT and stop by the red door. '
        self.assertEqual(locate(text,'Recovering: Go down'),(2,'go down. Turn LEFT and stop by the red door. '))
        self.assertEqual(locate(text,'Recovring: Turn left.'),(None,text))
        self.assertEqual(locate(text,'[STOP]'),(None,text))
        self.assertEqual(locate(text,'unobserved'),(None,text))

    def test_local_feedback_and_retraction(self):
        q=dict(word=3,alarm=False)
        self.assertEqual(feedback(1,[q,q],False),'unknown')
        self.assertEqual(feedback(1,[q,q],True),'progress')
        self.assertEqual(feedback(1,[dict(q,alarm=True)]*2,True),'relapse')
        self.assertEqual(feedback(None,[q,q],True),'unknown')
        p=('cut',{'C':(0,'unknown',0),'H':(1,'progress',12)})
        q=('cut',{'C':(1,'unknown',0),'H':(0,'relapse',12)})
        bank=update({},[p]*4)
        self.assertEqual(choose(bank,'cut','ACWPH'),'H')
        self.assertEqual(choose(bank,'cut','ACW'),'C')
        self.assertEqual(choose(update(bank,[q]*5),'cut','ACWPH'),'C')
        self.assertEqual(bank['cut']['pairs']['H']['judged'],0)

    def test_matched_and_deployed(self):
        with patch('core.evo_bridge.agent.WithHistory',mock_history),\
             patch('core.evo_bridge.memory.visual_gap',return_value=1.),\
             patch('core.evo_bridge.agent.visual_gap',return_value=1.):
            for paired in (False,True):
                with TemporaryDirectory() as temp:
                    e=Expert()
                    s=Bridge(Path(temp),Example(),e,Reader()).run({'cut':dict(chosen='H')},matched=paired)
                    self.assertEqual(s['anchor']['frame'],4)
                    self.assertEqual(s['command'],'Stop by the plant.')
                    self.assertEqual(list(s['outcomes']),['H','A','C','W','P','D'] if paired else ['H'])
                    h=s['outcomes']['H']
                    self.assertEqual(h['handback'],40)
                    self.assertEqual(h['slots'],[0,0,1,1,2,2,3,3])
                    self.assertEqual(h['feedback'],'progress')
                    if paired:
                        self.assertEqual(h['actions'],s['outcomes']['P']['actions'])
                        self.assertEqual(s['outcomes']['D']['command'],Example.instruction)
                    self.assertEqual(e.active,0)


if __name__=='__main__':unittest.main()
