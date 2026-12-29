"""Focused tests of evidence ownership, memory, and the incremental scoring path."""
import unittest
import numpy as np
from PIL import Image
from context_api import sources,cohort
from policy_runtime import Online,NavigationBank,local_delta
from adapter import Responses
from review_open import merge
from decisions import apply
from panel import PRIMARY,ALL


class MemoryTests(unittest.TestCase):
    def test_turn_stay_and_mentions(self):
        m=NavigationBank('Enter the second door on your left. Wait by the chair.',20)
        v=np.random.default_rng(3).integers(0,255,(120,160),dtype='uint8')
        f=np.array([1,0],dtype='float32')
        m.push(0,None,v,f)
        proposal=m.propose([2,1,1],proposal_id='first')
        self.assertEqual(len(m.frames),1)
        m.push(1,2,v,f,actor='expert',proposal_id=proposal)
        m.push(2,1,v)
        m.push(3,1,v,f,True)
        w=dict(start=0,end=3,views=[0,1,3],initial=0,stop=True,
               segment=dict(valid=True,verdict='ON_ROUTE',prefix='',views=[0,1,3]),
               read=dict(route='ok',observed='A door on the left and a door on the right.'))
        m.review(w,0)
        self.assertEqual(m.anchor,0)
        self.assertEqual(len(m.stays),1)
        self.assertEqual(m.stays[0]['views'],[0,1,2])
        self.assertEqual([e['side'] for e in m.edges if e['state']=='seen'],['left','right'])
        self.assertEqual(len({e['id'] for e in m.mentions}),2)
        self.assertFalse(any(e['state']=='traversed' for e in m.edges))
        self.assertNotEqual(m.active()['status'],'confirmed')
        self.assertEqual(m.candidate_actions[-1]['actions'],[0])
        self.assertEqual(m.frames[-1]['budget'],17)
        self.assertEqual(m.frames[-1]['executed'],'forward')
        ctx=m.handoff_context()
        self.assertFalse(ctx['return_verified'])
        ctx['target']['support'].clear()
        self.assertEqual(m.active()['support'],[3])
        with self.assertRaises(ValueError):m.push(4,1,v)

    def test_actual_causal_prefix(self):
        k='streamvln-40'
        c=dict(sources.fronts('open'))[k]
        blobs=sources.read(sources.DEST/'traces/open'/(k+'.json'))
        old=sources.ablated('open',k,blobs['records'],'local')
        expected=merge('open',k,c,blobs['memory'],old,'graph')
        replies=Responses('open',k)
        seen=[]
        def probe(q):
            self.assertEqual(q['t'],replies.active)
            seen.append(q['t'])
            return sources.read(cohort.OUT/'context/open/graph'/f"{k}-{q['t']}.json")
        monitor=Online(c['instruction'],'streamvln',500,PRIMARY,replies.ask,replies.stage,probe)
        with np.load(sources.DEST/'features/open'/(k+'.npz')) as z:
            gray=z['gray']
            features=dict(zip(z['ids'],z['features']))
        def image(t,select):
            self.assertLessEqual(t,replies.active)
            return gray[t],features[t] if select else None
        def thumbnail(t):
            self.assertLessEqual(t,replies.active)
            with Image.open(sources.ROOT/c['capture']/f'{t:04d}.png') as im:
                return np.asarray(im.convert('RGB').resize((48,36),Image.Resampling.BOX),dtype=np.float32)
        src=sources.source('open',k)
        for w,target in zip(src['windows'],expected):
            t=replies.active=w['end']
            d=monitor.advance(w,c['actions'][w['start']:t],image,thumbnail)
            self.assertEqual(monitor.prefix.rows[-1]['info'],target['info'])
            decision=apply(target,'streamvln',ALL[PRIMARY])
            self.assertEqual(d,dict(frame=t,stop=w['stop'],**decision))
            self.assertEqual(monitor.bank.frames[-1]['frame'],t)
        self.assertTrue(seen)
        self.assertEqual(len(monitor.bank.decisions),len(src['windows']))
        self.assertTrue(all(r['effective_at'] is None for r in monitor.bank.decisions))

if __name__=='__main__':unittest.main()
