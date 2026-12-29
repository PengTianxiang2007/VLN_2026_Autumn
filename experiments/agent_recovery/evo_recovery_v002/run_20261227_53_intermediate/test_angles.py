from unittest import TestCase,main
from interpolate import selected,extra,policy_for_arm,decide,dev,STATES,ARMS
from measure import interaction


class Midpoint(TestCase):
    def test_turn_budget_and_sign(self):
        for st,target in zip(STATES,(30,60)):
            for sign in (2,3):
                moves=extra(sign,st)
                self.assertEqual(len(moves),6)
                self.assertEqual(15*sum(1 if m==sign else -1 for m in moves),target)
                self.assertEqual(set(moves),{2,3})

    def test_corrected_heading(self):
        e,scene='12','test'
        sign=dev.side(e,scene)
        r=dict(eid=e,scene=scene,t=0,side=sign,h=2,actions=[1,sign])
        bank=dev.empty()
        bank['straight']={'history':[2,2],'original':[0,2]}
        self.assertEqual([(a['angle'],a['chosen']) for a in [selected(r,st,bank) for st in STATES]],
                          [(45,'history'),(75,'original')])
        alt=dict(r,actions=[1,5-sign])
        self.assertEqual([selected(alt,st,bank)['chosen'] for st in STATES],['history']*2)

    def test_slot_lengths(self):
        d=decide(dev.empty(),frame=16,cutoff=10,correction='FLRL')
        self.assertIs(policy_for_arm(d,d.arm,10),d)
        self.assertEqual([len(policy_for_arm(d,a,10).slots) for a in ARMS],[0,8,8])

    def test_signed_contrast(self):
        row={'scene':'a'}
        for k,v in zip(('deg30_history','deg30_original','deg60_history','deg60_original'),(1,0,0,1)):
            row.update({k:v,k+'_spl':.5*v})
        q=interaction([row,dict(row,scene='b')])
        self.assertEqual(q['delta_sr'],2)
        self.assertEqual(q['delta_spl'],1)
        self.assertEqual(q['p_scene'],.5)


if __name__=='__main__':main()
