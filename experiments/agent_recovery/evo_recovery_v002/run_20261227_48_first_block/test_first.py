"""The treatment edits one output, never the weights or the next generation."""
from itertools import product
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from first import FirstSensors,FirstBlock,HEADER,TokenConstraint,reference,first_difference
from analyse import decompose,compute_holm


class Inputs:
    def __init__(self):
        self.calls=[]
        self.model=SimpleNamespace(num_history=8)

    def generate(self,**kw):
        import torch
        self.calls.append(kw)
        target=HEADER+[111,999]
        seq=torch.empty((1,0),dtype=torch.long)
        saved=[]
        for token in target:
            raw=torch.zeros((1,151650))
            raw[0,token]=16.
            chosen=raw
            for rule in kw.get('logits_processor',[]):
                chosen=rule(seq,chosen)
            seq=torch.cat((seq,chosen.argmax(dim=-1,keepdim=True)),dim=1)
            saved.append(raw)
        return SimpleNamespace(sequences=seq,logits=saved)


class Checks(unittest.TestCase):
    def test_sensor_recording_window(self):
        class World:
            def step(self,a):
                self.obs={'depth':self}
            def tobytes(self):
                return b'frame'
            def image(self):
                return self
        model=SimpleNamespace(calls=0)
        sensor=FirstSensors(World(),model)
        sensor.step(1)
        model.calls=1
        sensor.step(1)
        sensor.step(2)
        model.calls=2
        sensor.step(3)
        self.assertEqual(len(sensor.sensors),2)
        self.assertNotEqual(*sensor.sensors)

    def test_interface_and_context(self):
        import torch
        torch.set_num_threads(1)
        target=HEADER+[112,999]
        net=Inputs()
        tapped=FirstBlock(net,target)
        args=dict(inputs=torch.ones((1,4),dtype=torch.long),images=torch.zeros((1,9,3,5,5)),
                  past_key_values=None,do_sample=False,num_beams=1)
        self.assertEqual(tapped.model.num_history,8)
        natural=FirstBlock(Inputs())
        self.assertEqual(natural.generate(**args).sequences[0].tolist(),HEADER+[111,999])
        out=tapped.generate(**args)
        self.assertEqual(out.sequences[0].tolist(),target)
        self.assertEqual(tapped.record['greedy'],natural.record['tokens'])
        self.assertGreater(tapped.record['nll'][3],15.)
        self.assertLess(natural.record['nll'][3],1.)
        self.assertEqual(first_difference({'first':tapped.record},{'first':natural.record}),3)
        later=tapped.generate(**dict(args,past_key_values='retained'))
        self.assertEqual(later.sequences[0].tolist(),HEADER+[111,999])
        self.assertNotIn('logits_processor',net.calls[-1])
        self.assertNotIn('output_logits',net.calls[-1])

    def test_force_with_library(self):
        import torch
        from transformers import LogitsProcessorList
        tap=TokenConstraint([2,0])
        chain=LogitsProcessorList([tap])
        raw=torch.arange(3,dtype=torch.float32).reshape(1,3)
        expect=raw.clone()
        ids=torch.empty((1,0),dtype=torch.long)
        self.assertEqual(chain(ids,raw).argmax().item(),2)
        self.assertEqual(chain(ids,raw).argmax().item(),0)
        self.assertTrue(torch.equal(raw,expect))
        with self.assertRaises(AssertionError):
            chain(ids,raw)

    def test_alias_never_changes_recipient(self):
        self.assertEqual(reference('HC',dict(C=[1],H=[1],R=[1])),'HH')
        self.assertEqual(reference('HR',dict(C=[1],H=[2],R=[1])),'HC')
        self.assertEqual(reference('CH',dict(C=[1],H=[2],R=[2])),'CH')
        self.assertEqual(reference('RH',dict(C=[1],H=[2],R=[2])),'RR')

    def test_exact_decomposition(self):
        for labels in product((0,1),repeat=4):
            d={}
            for tag,y in zip(('HH','HC','CC','CH'),labels):
                d['side_'+tag]=y
                d['side_'+tag+'_spl']=y*.37
            decompose(d,'side','C')
            self.assertEqual(d['side_C_L']+d['side_C_B'],labels[0]-labels[2])
        for vals,part in [((1,1,0,0),'L'),((1,0,0,1),'B')]:
            d={'side_'+tag+end:y for tag,y in zip(('HH','HC','CC','CH'),vals) for end in ('','_spl')}
            decompose(d,'side','C')
            self.assertEqual(d['side_C_'+part],1.)

    def test_holm(self):
        q={'C':dict(L=dict(p_scene=.1,p_episode=.4)),'R':dict(L=dict(p_scene=.07,p_episode=.2))}
        compute_holm(q)
        self.assertEqual(q['R']['L']['p_scene_holm'],.14)
        self.assertEqual(q['C']['L']['p_episode_holm'],.4)


if __name__=='__main__':
    unittest.main()
