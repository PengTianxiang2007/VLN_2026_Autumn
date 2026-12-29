"""A learner consumes an action pair. A later native run reconstructs the proposal at the alarm."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
from test_evo_resume import Expert,Example,Judge
from core.evo_turnback.arc import empty
from scripts.evo_episodes import run_one,native,read


class Detector(Judge):
    def check(self,trace,seq,p,checks,job='monitor'):
        alarm=super().check(trace,seq,p,checks,job)
        checks[-1].update(alarm=alarm,frames=list(range(trace.frame+1)))
        return alarm


class TestRecords(unittest.TestCase):
    def test_separate_audit(self):
        def history(exp,text,h,images):return exp.open(text,[i for i,_ in images],None)
        with TemporaryDirectory() as d,patch('core.evo_turnback.controller.WithHistory',history),\
             patch('core.evo_resume.anchor.visual_gap',return_value=1.):
            dest=Path(d)
            e=Expert()
            run_one(lambda _:Example(),e,Detector(),empty(),0,'123',dest,0)
            s=read(dest/'scored.json')
            self.assertEqual(list(s['outcomes']),['live'])
            self.assertEqual(read(dest/'actions_only.json'),{'correction':s['plan'],'after':'FFFFFS'})
            self.assertEqual(s['prefix'],read(dest/'commit.json')['prefix'])
            self.assertTrue((dest/s['archive']).is_file())
            self.assertTrue(native(Example(),e,s)['matched'])
            self.assertFalse(native(Example(),e,dict(s,pending=['left']))['matched'])
            self.assertEqual(e.active,0)


if __name__=='__main__':unittest.main()
