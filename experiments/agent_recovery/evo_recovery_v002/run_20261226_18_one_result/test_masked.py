from masked import block,empty,act,restore
from core.evo_bridge.choice import choose
import unittest


class TestSingle(unittest.TestCase):
    def test_mask_and_retraction(self):
        options=['A','C','P','H','D','W']
        def check(stage,bank,channel):
            seen=[]
            n=12 if stage==0 else 15
            def feed():
                for i in range(n):
                    chosen=act(bank,options,stage=stage,index=i)
                    warm=chosen=='H'
                    reward=int(warm if stage==0 else not warm)
                    field={'local':'feedback','terminal':'success'}[channel]
                    value=reward if channel=='terminal' else ('progress' if reward else 'relapse')
                    # Every unselected arm and every unrequested field is absent.
                    yield str(i),{'available':options,'outcomes':{chosen:{field:value}}}
            result,rows=block(feed(),bank,stage,channel,lambda r:seen.append(dict(r)))
            self.assertTrue(all('feedback' not in v for v in seen))
            self.assertEqual(len(rows),n)
            self.assertEqual(result['stay'],empty()['stay'])
            return result
        for signal in ('local','terminal'):
            new=check(0,empty(),signal)
            self.assertTrue(restore(new,'return'))
            self.assertEqual(choose(dict(protocol='single',counts=new),'full',options),'H')
            self.assertEqual(choose(dict(protocol='single',counts=new),'full',['A','C','W']),'C')
            newer=check(1,new,signal)
            self.assertEqual(newer['return'],{'cold':[5,11],'warm':[6,16]})
            self.assertFalse(restore(newer,'return'))

    def test_unknown_or_identical_no_label(self):
        cases=[('a',dict(available=['A'])),('b',dict(available=['A','C'])),
               ('c',dict(available=['A','C','W'],outcomes={'C':{'feedback':'unknown'}}))]
        result,_=block(cases,empty(),0,'local',lambda _:None)
        self.assertEqual(result,empty())


if __name__=='__main__':unittest.main()
