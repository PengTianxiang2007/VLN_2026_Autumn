"""Only control boundaries changed by the online transfer study, with in-memory fake navigation."""
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from test_evo_continuation import Fake,World
from core.evo_handoff.agent import Handoff
from core.evo_handoff.recovery import command,retrace,verify
from core.evo_handoff.rules import update,choose


def ask(trace,job,frames,data,system,**kw):
    assert frames==sorted(set(frames)) and 1<=len(frames)<=8 and max(frames)<=trace.frame
    assert not set(('scene','success','spl','episode_id','reference','distance_to_goal'))&set(data)
    if job=='verify':
        v=dict(event='STOP',before=data['handback'],after=max(frames),cue='wait at the plant')
    elif job=='assess':
        v=dict(decision='FIX',anchor=max(frames),next=2,cue='Look left',direction='LEFT',
               evidence=max(frames),fact='Wrong exit')
    elif job=='orient':
        v=dict(next=2,cue='Go to the plant')
    else:
        v=dict(cuts=[3,7],proof=[max(frames)],forks=[],evidence=max(frames),fact='wrong room',
               verdict='off' if job=='initial' else 'OFF_ROUTE')
    return {'answer':v}


class Test(unittest.TestCase):
    def test_inverse_sequence_and_blocked_steps(self):
        names=dict(F='forward',L='left',R='right')
        seq=[names[x] for x in 'FFLLFFRRRRFFLLLF']
        back=retrace(seq,2,{5})
        def traverse(actions,blocked):
            x=y=theta=0
            for i,a in enumerate(actions):
                if i in blocked:continue
                if a=='forward':
                    x+=math.cos(theta*math.pi/12);y+=math.sin(theta*math.pi/12)
                else:theta+=1 if a=='right' else -1
            return round(x,5),round(y,5),theta%24
        self.assertEqual(traverse(seq+back,{5}),traverse(seq[:2],set()))

    def test_preserve_last_condition(self):
        p=dict(instruction='Enter now.   Stop near the sink. ',goals=['Enter now.','Stop near the sink.'])
        self.assertEqual(command(p,2,'Turn around.'),'Turn around. Stop near the sink. ')
        self.assertEqual(command(p,2,'Stop near the sink.'),'Stop near the sink. ')

    @patch('core.evo_handoff.recovery.visual_gap',return_value=3.)
    @patch('core.evo_handoff.agent.visual_gap',return_value=3.)
    def test_both_native_consumers(self,*_):
        for first in ('A','C','K','T'):
            with TemporaryDirectory() as d:
                expert=Fake()
                agent=Handoff(Path(d),World(),expert,ask)
                with patch('core.evo_handoff.agent.Pausable',lambda factory,text:factory.open(text,[],None)):
                    row=agent.run({'route:local':{'promote':first}})
                self.assertEqual(agent.monitor.memory['progress']['proof'],[])
                self.assertEqual(list(row['outcomes'])[0],first)
                self.assertEqual(expert.live,0)
                outcomes=row['outcomes']
                self.assertEqual(set(outcomes),set('ACTK'))
                self.assertEqual(outcomes['A']['actions'],outcomes['C']['actions'])
                self.assertEqual(outcomes['K']['moves'],8)
                self.assertEqual(outcomes['T']['actions'],outcomes['K']['actions'])
                self.assertTrue(outcomes['C']['command'].endswith('Stop by the plant.'))
                self.assertTrue(outcomes['T']['command'].endswith('Stop by the plant.'))

    def test_forget_unsupported_rule(self):
        c='route:return'
        good=dict(success=1,local='expert',moves=0)
        bad=dict(success=0,local='unknown',moves=8)
        pairs=[(c,{'K':bad,'C':good})]*3
        m=update({},pairs)
        self.assertEqual(choose(c,'ACTK',m),'C')
        self.assertEqual(choose(c,'ACTK',update(m,[(c,{'K':good,'C':bad})]*4)),'K')


if __name__=='__main__':unittest.main()
