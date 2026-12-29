"""Only decoupling, causality and interpretation at the new memory boundary."""
import unittest
from copy import deepcopy
import numpy as np
from bridge import ROOT,phrases
from core.evo_recovery.landmarks import LandmarkMemory,turns,endpoint_role
from compare_views import question,Gate
from select_policy import decision,can_change


class LandmarkTests(unittest.TestCase):
    def test_two_doors_are_two_mentions(self):
        text='Pass the first door. Enter the second door. Stop next to the couch.'
        a,b,goal=phrases(text)
        self.assertTrue(a['repeated'] and b['repeated'])
        self.assertNotEqual(a['mention'],b['mention'])
        self.assertTrue(b['ordinal'] and goal['goal'] and not b['goal'])
        self.assertEqual(phrases('Do not enter the kitchen. Stop by the red sofa.')[0]['label'],'red sofa')

    def test_other_objects_do_not_define_the_endpoint(self):
        text='Turn right at the clock and travel through the kitchen. Stop at the chair to the left of the sofa.'
        roles={x['label']:endpoint_role(text,x) for x in phrases(text)}
        self.assertEqual(roles['clock'],'intermediate')
        self.assertEqual(roles['sofa'],'reference')
        self.assertEqual(roles['chair'],'direct')
        text='Walk through the last archway.'
        self.assertEqual(endpoint_role(text,phrases(text)[-1]),'final_transition')

    def test_turn_alone_cannot_prove_departure(self):
        m=LandmarkMemory('Stop by the lamp.', ['lamp'],np.ones((1,1,1)),1,0)
        frames=[]
        def add(t,place,advanced,score,what='forward',seen='advanced'):
            frames.append(dict(frame=t,executed=what,motion=seen))
            m.observe(dict(frame=t,place_id=place,advanced=advanced,visit_id=t),[score])
            return m.update(dict(t=t,active=0,allow_return=False),frames)
        add(0,0,0,-9,None,'start')
        add(1,1,1,-2)
        before=add(2,2,2,-1)
        self.assertTrue(before['approach'])
        for i in range(3,8):
            state=add(i,2,2,-9,'left','rotation')
            self.assertFalse(state['departed'])
            self.assertFalse(state['turns'])
        for i in range(8,20):
            state=add(i,i-5,i-5,-9)
        self.assertEqual(state['turns'][-1]['confirmed_at'],9)
        self.assertTrue(state['departed'])
        self.assertFalse(before['departed'])
        self.assertEqual(before['target']['advanced_after'],0)
        self.assertEqual(before['target']['peak'],2)
        with self.assertRaises(ValueError):
            m.observe(dict(frame=16,visit_id=20),[1])

    def test_frozen_no_query_equivalence(self):
        from index_views import episodes
        from select_policy import PANEL,apply
        from supported import PANEL as parent,apply as default
        k,c,m,rows=next(episodes('open'))
        ex='asena' if k.startswith('asena') else 'streamvln'
        gate=Gate()
        for r in rows:
            t=r['t']
            r.update(available=gate.due(r,ex),margin=None)
            for p in PANEL.values():
                if not can_change(r,ex,p):
                    self.assertEqual(apply(r,ex,p),default(r,ex,parent['M13']))
            abc=[question(r,c['instruction'],m['frames'][:t+1],c['actions'][:t],arm)
                 for arm in ('timeline','even')]
            self.assertEqual(len(abc[0]['ids']),len(abc[1]['ids']))
            self.assertTrue(all(x['ids'][-1]==t and len(x['ids'])<=8 for x in abc))


if __name__=='__main__':unittest.main()
