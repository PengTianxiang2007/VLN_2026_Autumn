"""No score access. The same release must produce the same decision under either dataset tag."""
from unittest import TestCase,main
import held_positions as h
from score_held import adjust
from run_held import ARMS


class TestTransport(TestCase):
    def test_limits(self):
        good=dict(status='ready',actions=[2,1,3],t=1,goal_dist=3,moves=58,h=493)
        for k,v,r in [('goal_dist',3,'ready'),('goal_dist',2.999,'near'),('moves',59,'budget_for_yaw'),
                      ('h',494,'budget_for_yaw'),('actions',[1,2,2],'no_translation')]:
            self.assertEqual(h.retain({**good,k:v}),r)

    def test_rules(self):
        bank=h.dev.empty()
        bank['straight']['history']=[3,4]
        bank['straight']['original']=[1,4]
        record=dict(t=1,eid='1',scene='a',actions=[1,1],side=h.side('1','a'))
        labels=h.assign([record],bank)
        self.assertEqual([q['chosen'] for q in labels],['history','original'])
        self.assertEqual(labels,h.assign([dict(record,src='rxr')],bank))

    def test_family(self):
        v={'p_scene':.02,'p_episode':.01}
        q=dict(n=10,mechanism={'history_minus_original':v},paired={a:v for a in ARMS})
        m=adjust({'rxr':q,'r2r':q})
        self.assertAlmostEqual(m['p_scene']['choice']['rxr/history'],.12)
        self.assertAlmostEqual(m['p_episode']['mechanism']['r2r'],.02)


if __name__=='__main__':main()
