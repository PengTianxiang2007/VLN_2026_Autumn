"""Focused causal and evidence checks. No GPU, endpoints, labels or navigation."""
import unittest
import numpy as np
import cv2
from sources import ROOT,DEST,fronts,read,source,verify
from adapter import SpatialMonitor,Responses
from core.evo_recovery.spatial import RouteMemory,geometry,motion,words
from inquiry import Gate,query


class SpatialTests(unittest.TestCase):
    def setUp(self):
        self.view=np.random.default_rng(14).integers(0,255,(120,160),dtype='uint8')
        self.feature=np.ones(4,dtype='float32')/2

    def test_blocked_is_not_a_crossing(self):
        m=RouteMemory('Go through the second door. Stop at the desk.')
        m.push(0,None,self.view,self.feature)
        m.push(1,1,self.view)
        m.push(2,1,self.view,self.feature,True)
        self.assertEqual(m.edges[0]['state'],'blocked')
        self.assertIsNone(m.edges[0]['target'])
        self.assertEqual(len(m.places),1)
        self.assertEqual(len(m.visits),2)
        self.assertIn('ordinal',m.active()['relation'])
        m.review(dict(start=0,end=2,stop=True,read=dict(route='ok',observed='There is a door on the left.')),0)
        self.assertEqual(m.edges[-1]['state'],'seen')
        self.assertNotEqual(m.active()['status'],'confirmed')
        with self.assertRaises(ValueError):m.push(3,1,self.view)

    def test_revision_keeps_old_evidence(self):
        m=RouteMemory('Turn right. Enter the kitchen. Wait by the fridge.')
        m.push(0,None,self.view,self.feature)
        m.push(1,2,self.view,self.feature)
        m._update(0,'confirmed',[0],0,'validated_prefix')
        m._update(1,'confirmed',[1],1,'validated_prefix')
        m._update(0,'disputed',[1],1,'contradiction')
        self.assertEqual(m.clauses[0]['support'],[0])
        self.assertEqual(m.clauses[0]['contradict'],[1])
        self.assertEqual(m.clauses[1]['status'],'pending')
        with self.assertRaises(ValueError):m._update(0,'confirmed',[4],1,'future')

    def test_visual_alias_and_return(self):
        self.assertTrue(geometry(self.view,self.view)['aligned'])
        self.assertIsNone(geometry(self.view,np.fliplr(self.view)))
        self.assertTrue(RouteMemory('Go back to the first door.').permits_return)
        self.assertFalse(RouteMemory('Stop in the back room.').permits_return)

    def test_real_prefix_matches_saved_queries(self):
        k='streamvln-247'
        c=dict(fronts('open'))[k]
        src=source('open',k)
        saved=read(DEST/'traces/open'/(k+'.json'))
        a=Responses('open',k)
        m=SpatialMonitor(c['instruction'],verify()['policies']['v106']['streamvln'],a.ask,a.stage)
        gate=Gate()
        with np.load(DEST/'features/open'/(k+'.npz')) as f:
            gray=f['gray']
            sig=dict(zip(f['ids'],f['features']))
        def view(t,need):
            self.assertLessEqual(t,a.active)
            return gray[t],sig[t] if need else None
        repeats={x['t']:x for x in src['extra']['repeat']}
        n=0
        for w,old in zip(src['windows'],saved['records']):
            t=a.active=w['end']
            r=m.advance(w,c['actions'][w['start']:t],view,repeats.get(t))
            self.assertEqual(r,old)
            if gate.due(r):
                now=query(r,m.memory.visits,m.memory.clauses,c['actions'][:t],'spatial')
                then=query(r,saved['memory']['visits'],saved['memory']['clauses'],c['actions'][:t],'spatial')
                self.assertEqual(now,then)
                n+=1
        self.assertGreater(n,0)

if __name__=='__main__':unittest.main()
