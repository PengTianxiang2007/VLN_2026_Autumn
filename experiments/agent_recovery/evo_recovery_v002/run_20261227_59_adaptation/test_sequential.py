"""No evaluation outcomes, simulator, network or model needed."""
import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import replay_learning as r
from sequential import update


class Checks(unittest.TestCase):
    def setUp(self):
        self.bank=r.read(r.TRAIN)

    def test_loss_boundary(self):
        for z,k in [('straight',21),('turned',31)]:
            cell=self.bank[z]
            self.assertEqual(r.losses_to_switch(cell),k)
            a=r.prefer(cell)
            update(self.bank,[(z,a,0)]*(k-1))
            self.assertEqual(r.prefer(cell),a)
            update(self.bank,[(z,a,0)])
            self.assertNotEqual(r.prefer(cell),a)

    def test_hiding_and_clock(self):
        calls=[]
        def log(e,a):
            calls.append((e,a))
            return int(a==r.COLD)
        groups=[('A',[(str(i),'F',None) for i in range(1,6)]+[('stop','','A')]),
                ('B',[(str(i),'F',None) for i in range(6,11)])]
        d,t=r.simulate(self.bank,'refresh',groups,log,True)
        self.assertEqual(calls,[(e,u['chosen']) for e,u in d.items() if 'bit' in u])
        self.assertEqual([q['rank'] for q in d.values() if q['probe']],[2,4,7,10])
        self.assertEqual((d['5']['preferred'],d['6']['preferred']),(r.WARM,r.COLD))
        self.assertEqual(t[0]['after'],t[1]['before'])
        self.assertEqual(self.bank,r.read(r.TRAIN))

    def test_one_and_later_updates(self):
        first=[('A',[(str(i),'F',None) for i in range(4)])]
        later=first+[('B',[(str(i),'F',None) for i in range(4,13)]),('C',[('13','F',None)])]
        def bit(e,a):return int(a==(r.COLD if int(e)<4 else r.WARM))
        plans={m:r.simulate(self.bank,m,later,bit)[0] for m in ['once','refresh']}
        self.assertTrue(all(plans['once'][str(i)]==plans['refresh'][str(i)] for i in range(13)))
        self.assertEqual(plans['once']['13']['preferred'],r.COLD)
        self.assertEqual(plans['refresh']['13']['preferred'],r.WARM)

    def test_one_batch_restart(self):
        items=[(str(i),'FRRRR',None) for i in range(20)]
        for method in r.METHODS:
            a,_=r.simulate(self.bank,method,[('A',items)],lambda e,a:0)
            b,_=r.simulate(self.bank,method,[('A',items)],lambda e,a:1)
            self.assertEqual([q['chosen'] for q in a.values()],[q['chosen'] for q in b.values()])


if __name__=='__main__':unittest.main()
