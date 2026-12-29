import unittest
from core.evo_turnback.arc import empty,threshold,stop_turn,bearing,experience,update


class ArcTests(unittest.TestCase):
    def test_arc(self):
        # Starts facing the alarm after a full 180 degree final turn.
        for left in 'LR':
            q='F'*8+left*12
            self.assertAlmostEqual(bearing(q),0)
            self.assertEqual(stop_turn(q,0),q)
            self.assertEqual(stop_turn(q,90),q[:-6])
            self.assertAlmostEqual(bearing(stop_turn(q,90)),90)
            self.assertEqual(stop_turn(q,180),'F'*8)
            self.assertEqual(stop_turn('R'*3+q,90),'R'*3+q[:-6])
            self.assertEqual(stop_turn('FFFF'+left*12,90),'FFFF'+left*12)
        # Changing the threshold may drop turns but no translations or intermediate turns.
        seq='FFFFFFLLLLLLFFFFFFRR'
        self.assertTrue(stop_turn(seq,180).startswith(seq.rstrip('R')))
        self.assertEqual(stop_turn('FFFFFFFF',90),'FFFFFFFF')

    def test_learning(self):
        x='FFFFFFFF'+'L'*12
        hit=experience(x,'FFFF')
        self.assertEqual(hit[1],'revisit')
        self.assertEqual(experience('FFFFFFFF','S')[1],'unknown')
        pre=empty()
        scores=update(pre,[hit,(60,'away'),(None,'unknown')])
        self.assertEqual(threshold(pre),0)
        self.assertEqual(threshold(scores),15)
        scores=update(scores,[(45,'revisit')])
        self.assertEqual(threshold(scores),60)
        self.assertEqual(threshold(update(scores,[(0,'away')]*3)),0)
        self.assertEqual(threshold(update(empty(),[(180,'revisit')])),0)


if __name__=='__main__':unittest.main()
