"""Only the observed arm updates. Replacing a proposal must preserve the prefix and smoothing window."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from test_evo_resume import Example, Expert
from core.evo_recovery import ACTIONS
from core.evo_reconsider.policy import choose, empty, update, greedy
from core.evo_reconsider.agent import replace_proposal
from scripts.evo_reconsider import run_one, read


class Judge:
    def check(self, trace, seq, p, checks, job='monitor'):
        score = 10. if job == 'monitor' and trace.frame == 10 else -1.
        window = [r['score'] for r in checks[-2:]]+[score]
        risk = sum(window)/len(window)
        checks.append(dict(score=score, risk=risk, t=trace.frame, alarm=risk>2.54,
                           proposal=[ACTIONS.index(a) for a in p['actions']], frames=list(range(trace.frame+1))))
        return checks[-1]['alarm']


class TestReconsider(unittest.TestCase):
    def test_update_excludes_unobserved(self):
        bank = empty()
        win = dict(context='still', choice='V', success=1)
        lose = dict(context='still', choice='D', success=0)
        one = update(bank, [win, win, lose])
        self.assertEqual(greedy(one['still']), 'D')
        two = update(one, [lose])
        self.assertEqual(greedy(two['still']), 'V')
        self.assertEqual(greedy(two['cleared']), 'D')
        self.assertEqual(choose(two, 'still', False, True), 'D')
        self.assertEqual(choose(two, 'still', True, True), 'D')
        self.assertEqual(bank, empty())
        with self.assertRaises(ValueError):
            update(two, [dict(win, path='sample')])

    def test_same_frame_rescore(self):
        checks = [dict(t=i,score=x,alarm=(i==10),frames=list(range(i+1))) for i,x in [(2,-1.),(6,-1.),(10,10.)]]
        old = dict(generated=True, instruction='walk', actions=['left'])
        def rescore(a):
            return replace_proposal(Judge(), type('Trace',(),{'frame':10}), [], checks, old, dict(old,actions=[a]))
        self.assertEqual(rescore('stop'), ('cleared','stop',None))
        self.assertEqual(rescore('left'), ('still','identical',None))
        self.assertEqual(rescore('forward')[2]['risk'], -1.)
        self.assertEqual(len(checks),3)
        self.assertEqual(checks[-1]['score'],10.)

    def test_single_execution_and_reuse(self):
        def history(exp, text, h, ims):
            return exp.open(text, [i for i,_ in ims], None)
        for flip in (False,True):
            with TemporaryDirectory() as d, patch('core.evo_resume.anchor.visual_gap',return_value=1.), \
                 patch('core.evo_turnback.controller.WithHistory',history):
                e = Expert()
                folder = Path(d)
                run_one(lambda _: Example(),e,Judge(),empty(),0,'123',folder,0,flip=flip,train=True)
                s = read(folder/'scored.json')
                self.assertEqual(list(s['outcomes']),['live'])
                self.assertEqual(read(folder/'terminal.json'), dict(context='still',choice='V' if flip else 'D',success=1))
                if not flip:
                    self.assertEqual(s['expert_calls'], 11+1+38)
                    self.assertEqual(s['outcomes']['live']['initial'],s['probe'])
                self.assertEqual(e.active,0)


if __name__=='__main__':unittest.main()
