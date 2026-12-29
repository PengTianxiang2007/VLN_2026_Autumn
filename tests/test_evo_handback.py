from contextlib import nullcontext
from unittest import TestCase, main
from unittest.mock import patch, Mock

from core.evo_handback import load_state, decide, next_block


class ExternalHandoff(TestCase):
    def test_one_observation_at_a_time(self):
        g0=load_state('zero')
        a=decide(g0,frame=15,correction='LFRR')
        b=decide(g0,frame=15,correction='LFRR',explore=True)
        g1=next_block(g0,[(a,0),(b,1),(b,1)])
        self.assertEqual(decide(g1,frame=15,correction='FR').arm,'original')
        g2=next_block(g1,[(a,0)])
        low=decide(g2,frame=19,correction='FRRR',cutoff=13)
        high=decide(g2,frame=19,correction='FLLLLLL')
        self.assertEqual((low.arm,low.angle),('history',45))
        self.assertEqual(low.slots,(0,1,3,4,6,8,9,11))
        self.assertEqual((high.arm,high.angle,high.slots),('original',90,()))
        self.assertEqual(g0,load_state('zero'))
        self.assertEqual(next_block(g2,[(b,0),(b,0),(a,1),(a,1)])['straight'],
                         {'history':[2,4],'original':[2,4]})
        with self.assertRaises(ValueError):a.feedback(None)
        with self.assertRaises(ValueError):decide(g0,frame=7,correction='FS')
        with self.assertRaises(ValueError):decide(g0,frame=7,correction='F',cutoff=8)

    def test_session_lifetime(self):
        e=Mock()
        e.name='streamvln'
        e.isolate.side_effect=nullcontext
        bank=load_state('zero')
        for warm in (False,True):
            d=decide(bank,frame=13,correction='FR',explore=warm)
            history=Mock(side_effect=lambda i:i)
            with patch('core.evo_handback.WithHistory') as loader:
                expected=loader.return_value if warm else e.open.return_value
                expected.propose.return_value=dict(frames=[*d.slots,13],generated=True)
                with d.resume(e,'Turn right',{},history) as (session,plan):
                    self.assertIs(session,expected)
                    self.assertEqual(plan['frames'],[*d.slots,13])
                expected.close.assert_called_once_with()
                self.assertEqual(history.call_count,8 if warm else 0)

    def test_example_retains_exact_slots_and_reads_current(self):
        from scripts.evo_handback_example import replay, VIEWS, EID
        expert = Mock(name='resident')
        expert.name = 'streamvln'
        expert.isolate.side_effect = nullcontext
        for warm in (False, True):
            bank = load_state('zero')
            if warm:
                bank['straight'] = {'history':[2,2], 'original':[0,2]}
            world = Mock(done=False)
            world.obs = {'depth':Mock()}
            world.obs['depth'].tobytes.return_value = b'depth'
            seen = []
            def observe():
                seen.append(world.step.call_count)
                rgb = Mock()
                rgb.tobytes.return_value = bytes([seen[-1]])
                return rgb
            world.image.side_effect = observe
            world.step.side_effect = lambda a:setattr(world,'done',a==0)
            world.score.return_value = dict(episode_id=EID)
            slots = [0,4,8,12,17,21,25,29]
            with patch('core.evo_handback.WithHistory') as loader:
                session = loader.return_value if warm else expert.open.return_value
                session.propose.return_value = dict(generated=True, actions=['stop'],
                                                     frames=(slots if warm else [])+[40])
                r = replay(world,expert,bank,VIEWS['aligned'])
                self.assertEqual(seen, slots+[40])
                self.assertEqual(r['retained'],slots)
                self.assertEqual(len(r['slots']),8 if warm else 0)
                self.assertEqual(r['total_steps'],41)


if __name__=='__main__':main()
