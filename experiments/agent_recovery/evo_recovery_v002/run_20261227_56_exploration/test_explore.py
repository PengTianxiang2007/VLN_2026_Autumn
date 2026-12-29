"""Pure checks for #56. No world, labels or training outcomes needed."""
import unittest
from explore import sample,assign,threshold,summarize,train,update,empty,stop_turn,EPS

class Exploration(unittest.TestCase):
    bank=[10,16,16,20]+[0]*8
    whole='FFFFFFLLLLLLLLLLLL'

    def test_fixed_draws(self):
        rows=train.rows()
        picks=sample(rows)
        self.assertEqual([sum(picks[e] for e in group) for group in train.groups()],[0,114,122,137])
        self.assertEqual(sample(rows[::-1]),picks)

    def test_zero_and_no_control(self):
        self.assertEqual(assign(None,True,self.bank)['plan'],'A')
        self.assertFalse(assign({'whole':'','plan':'D'},False,self.bank)['new'])
        self.assertFalse(assign({'whole':'FFFFFF','plan':'FFFFFF'},True,self.bank)['new'])

    def test_replay_only_identical(self):
        c={'whole':self.whole,'plan':stop_turn(self.whole,60)}
        self.assertFalse(assign(c,False,self.bank)['new'])
        self.assertTrue(assign(c,True,self.bank)['new'])
        self.assertEqual(assign(c,True,self.bank)['plan'],self.whole)
        self.assertTrue(assign(c,False,empty())['new'])

    def test_out_of_support(self):
        b=update(self.bank,[(60-EPS/2,'away'),(61,'revisit'),(None,'unknown')])
        self.assertEqual(self.bank[:4],b[:4])
        self.assertGreaterEqual(threshold(b),60)

    def test_feedback_can_reverse(self):
        obs=[dict(alpha=45.,label='away',lower=True,below60=True,drift=[]) for _ in range(5)]
        plan=dict(k=1,greedy=60,jobs={str(i):dict(explore=True,new=True) for i in range(5)})
        info,b=summarize(plan,obs,self.bank)
        self.assertEqual(info['below'],5)
        self.assertEqual(info['delta'],-5)
        self.assertEqual(threshold(b),30)  # first of tied 30 and 45
        info,b=summarize(plan,obs[:1]+[dict(obs[0],label='revisit')],self.bank)
        self.assertEqual(info['delta'],0)
        self.assertEqual(b,self.bank)


if __name__=='__main__':unittest.main()
