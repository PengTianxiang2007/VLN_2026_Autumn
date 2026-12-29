"""Focused checks on the assigned terminal bit, decision space and actual trajectory files."""
from pathlib import Path
from itertools import product
import sys
import unittest

ROOT=Path(__file__).resolve().parents[4]
sys.path[:0]=[str(ROOT),str(Path(__file__).resolve().parent)]
import train as t
from core import evo_boundary as b


class TestBoundary(unittest.TestCase):
    def test_family(self):
        self.assertEqual(len(set(b.RULES)),26)
        self.assertEqual(b.fit(b.empty()),[b.COLD]*13)
        for bits in b.RULES:
            self.assertLessEqual(sum(i!=j for i,j in zip(bits,bits[1:])),1)
            self.assertEqual(b.fit([1 if v else -1 for v in bits]),[b.WARM if v else b.COLD for v in bits])
        self.assertEqual(b.fit([2]+[-5]*11+[2]),[b.COLD]*12+[b.WARM])

    def test_expected_vote(self):
        for first,sign,c,h in product((False,True),(-1,1),(0,1),(0,1)):
            bank=[sign]*13
            out=[b.draw(bank,90,first=first,ticket=j) for j in range(6)]
            delta=0
            for a,p in out:
                self.assertEqual(p,out.count((a,p)))
                y=h if a==b.WARM else c
                new=b.update(bank,[(90,a,p,y)])
                delta+=new[6]-sign
                self.assertEqual(new[:6]+new[7:],[sign]*12)
            self.assertEqual(delta,24*(h-c))
            self.assertEqual(bank,[sign]*13)
        for bad in [(45,b.COLD,3,None),(10,b.WARM,2,0),(45,b.COLD,1,1)]:
            with self.assertRaises(ValueError):b.update(b.empty(),[bad])

    def test_commands(self):
        bank=[1]*5+[-1]*8
        for n in range(25):
            beta=15*min(n,24-n)
            d=b.decide(bank,frame=60,cutoff=40,correction='LFR'+'L'*(n+1))
            self.assertEqual(d.angle,beta)
            self.assertEqual(d.arm,b.fit(bank)[beta//15])
            self.assertEqual(d.slots,tuple(range(0,40,5)) if beta<=60 else ())

    def test_assignments(self):
        data=t.read(t.OUT/'positions.json')
        seen=set()
        for k in range(4):
            q=t.assignments(data,k,b.empty())
            self.assertEqual(q,t.assignments(data[::-1],k,b.empty()))
            rows=q['labels']
            self.assertTrue(rows)
            for a in rows:
                self.assertNotIn(a['eid'],seen)
                seen.add(a['eid'])
                self.assertEqual(3 if k==0 else 2 if a['arm']==b.WARM else 4,a['p6'])
        self.assertEqual(len(seen),234)


if __name__=='__main__':unittest.main()
