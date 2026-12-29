import unittest
import hashlib
import sys
from types import SimpleNamespace
from unittest.mock import patch
from contextlib import nullcontext
from window import execute
from window import (ARMS,VIEWS,MAP,assignment,inputs,design,check,observe,OUT,sample_before)
from score_windows import mark,outcomes


class History(unittest.TestCase):
    def test_rollout_with_integer_action_boundary(self):
        class Trial:
            instruction='turn at the corner'
            def reset(self):
                self.done=False
                self.keys=[]
                self.env=SimpleNamespace(sim=SimpleNamespace(get_agent_state=lambda:SimpleNamespace(
                    position=SimpleNamespace(tolist=lambda:[0,0,0]),rotation=None)))
                self.obs={'depth':self}
            def image(self):return SimpleNamespace(tobytes=lambda b=self.tobytes():b)
            def tobytes(self):return bytes(self.keys)
            def step(self,code):
                assert type(code)==int and 0<=code<=3 and not self.done
                self.keys.append(code)
                self.done=code==0
            def score(self):
                assert self.done
                return dict(episode_id='e',scene='a',success=0,spl=0.)
        class Prediction:
            def __init__(self,ids):
                self.ids=ids
                self.future=iter(['forward','right','stop'])
            def propose(self,obs,t):
                cmd=next(self.future)
                return dict(generated=True,actions=[cmd],frames=self.ids+[t])
            def close(self):pass
        r=dict(eid='e',b=1,t=2,arrival='RF',correction='RFL',before='FL',instruction=Trial.instruction,
               fingerprint=hashlib.sha256(bytes([255,1,1,2,1,2])).hexdigest())
        factory=SimpleNamespace(isolate=nullcontext,open=lambda *args:Prediction([]))
        quat=SimpleNamespace(quat_to_coeffs=lambda q:SimpleNamespace(tolist=lambda:[0,0,0,1]))
        with patch.dict(sys.modules,{'habitat_sim.utils.common':quat}),patch('window.WithHistory',
                    lambda expert,text,h,slots:Prediction([j for j,_ in slots])):
            for v,a in assignment(r):
                w=Trial()
                doc=execute(w,factory,r,v,a)
                check(doc,r,v,a)
                self.assertEqual(doc['actions'],design(r,v,a)[0]+'FRS')
                self.assertEqual(w.keys[-3:],[1,3,0])

    def test_assigned(self):
        for r in inputs():
            items=assignment(r)
            self.assertEqual(len(items),len(set(items)))
            self.assertEqual(set(items),{(v,k) for v in VIEWS for k in ARMS})
            for view in VIEWS:
                command,_,_=design(r,view,'C')
                for label in ARMS:
                    path,ids,sources=design(r,view,label)
                    self.assertEqual(path,command)
                    if label=='C':
                        self.assertEqual(ids+sources,[])
                    elif label=='R':
                        self.assertEqual(sources,[len(path)]*8)
                        self.assertEqual(ids,sample_before(r['b']))
                    else:
                        cutoff={'B':r['b'],'T':r['t'],'H':len(path)}[label]
                        self.assertEqual(ids,sources)
                        self.assertLess(max(sources),cutoff)
                    self.assertEqual(assignment(dict(r,legacy_outcome=1)),items)

    def test_input_only(self):
        class W:
            def image(self):return 91
        self.assertEqual(observe(W(),[1,1,2],[1,1,2],{1:10,2:12}),[(1,10),(1,10),(2,12)])
        self.assertEqual(observe(W(),[91]*8,list(range(8)),{}),[(i,91) for i in range(8)])

    def test_check_rejects_unverified_repeat(self):
        r=inputs()[0]
        prefix,ids,frames=design(r,'arrival','R')
        q=dict(view='arrival',seed=100,arm='R',episode_id=r['eid'],sources=frames,slots=ids,hashes=['h']*8,
               handback=len(prefix),moves=len(prefix)-r['t'],actions=prefix+'S',success=0,spl=0.,
               initial=['stop'],point=dict(rgb='h'))
        check(q,r,'arrival','R')
        for changes in (dict(hashes=['other']*8),dict(sources=ids),dict(arm='H'),dict(initial=['left'])):
            with self.assertRaises(AssertionError):check(dict(q,**changes),r,'arrival','R')

    def test_replay_changes(self):
        self.assertEqual(mark(1,0,1,0)['same'],1)
        self.assertEqual(mark(0,1,1,0)['reversed'],1)
        self.assertEqual(mark(1,1,1,0)['lost'],1)
        self.assertEqual(mark(0,1,0,0)['gained'],1)
        self.assertFalse(any(mark(0,0,0,0).values()))

    def test_macro(self):
        r=dict(eid='0',scene='a',native=0,native_spl=0.,b=1,samples_late=1,arrival_C_moves=3,restore_C_moves=5)
        for view in VIEWS:
            for k in ARMS:
                y=int(k=='B')
                r[view+'_'+k]=r[k]=y
                r[view+'_'+k+'_spl']=r[k+'_spl']=y*.7
                for col in ('unique','forward','advance','same_plan','same_outcome','same_spl','same_actions'):
                    r[view+'_'+k+'_'+col]=1
            r.update({view+'_'+k:v for k,v in mark(0,1,0,1).items()})
        q=outcomes([r,dict(r,eid='1',scene='b')])
        self.assertEqual(q['arms']['B']['success'],4)
        self.assertEqual(q['comparisons']['T']['delta_sr'],1.)
        self.assertEqual(q['agreement']['same'],dict(views=4,tasks=2))
        self.assertEqual(q['paired_replay']['denominator'],8)


if __name__=='__main__':unittest.main()
