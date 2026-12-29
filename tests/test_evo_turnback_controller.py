from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from unittest import TestCase,main
from test_evo_resume import Expert,Example,Judge
from core.evo_turnback.arc import empty
from core.evo_turnback.controller import Turnback,feedback


class Tests(TestCase):
    def test_single_and_diagnostic(self):
        def history(exp,text,h,images):
            self.assertEqual([i for i,_ in images],[0]*8)
            return exp.open(text,[i for i,_ in images],None)
        for matched in (False,True):
            with TemporaryDirectory() as td,patch('core.evo_turnback.controller.WithHistory',history),patch('core.evo_resume.anchor.visual_gap',return_value=1.):
                env=Example()
                e=Expert()
                controls=dict(native='native',initial=0,right_angle=90,arrival='arrival',clear='clear') if matched else None
                def commit(c):
                    self.assertEqual(len(env.moves),10)
                    self.assertEqual(c['b'],1)
                    self.assertEqual(len(c['plan']),33)
                s=Turnback(Path(td),env,e,Judge()).run(empty(),controls=controls,commit=commit)
                self.assertEqual(s['outcomes']['live']['moves'],33)
                self.assertEqual(s['outcomes']['live']['slots'],[0]*8)
                self.assertEqual(feedback(s),dict(correction=s['plan'],after='FFFFFS'))
                self.assertEqual(e.active,0)
                if matched:
                    self.assertEqual(list(s['outcomes']),['live','native','right_angle','arrival','clear'])
                    self.assertEqual(s['aliases'],dict(initial='live'))
                    self.assertEqual([s['outcomes'][a]['moves'] for a in ['right_angle','arrival']],[27,21])
                else:self.assertEqual(list(s['outcomes']),['live'])


if __name__=='__main__':main()
