"""Narrow invariants for accepting or discarding an unexecuted native plan."""
import unittest
from types import SimpleNamespace

from core.evo_handoff.stream import Pausable,sample_before


class Dummy:
    def __init__(self):
        self.num_frames=32
        self.model=SimpleNamespace(reset_for_env=lambda i:None)
        self.sim_sensors_config=SimpleNamespace(rgb_sensor=None)
    def get_intrinsic_matrix(self,unused):return None
    def parse_actions(self,text):return list(text)
    def policy_segment(self,env,obs,command,slot,intrinsic,on_plan):
        i=0
        while True:
            actions=self.parse_actions([1,2,1] if i==0 else [3,3])
            on_plan(i,[i],actions[:],None)
            while actions:
                yield actions.pop(0)
                i+=1


class Test(unittest.TestCase):
    def test_causal(self):
        self.assertEqual(sample_before(32),list(range(0,32,4)))
        self.assertTrue(all(0<=i<3 for i in sample_before(3)))

    def test_cache_rollover_after_refresh(self):
        s=Pausable(SimpleNamespace(policy=Dummy(),env=None,slots={0}),'go')
        s.origin=0
        s.state['realign']=True
        queue=s.policy.parse_actions([1,3,1,1])
        s._plan(63,[63],queue[:],'')
        self.assertEqual((queue,s.pending,s.boundary_trim),([1],[1],3))
        queue=s.policy.parse_actions([1,1,2,2])
        s._plan(64,[64],queue[:],'')
        self.assertEqual(queue,[1,1,2,2])
        s.close()

    def test_private_queue(self):
        # Set a dummy generator after initialization so no Habitat import is needed.
        factory=SimpleNamespace(policy=Dummy(),env=None,slots={0,1})
        a=Pausable(factory,'go')
        b=Pausable(factory,'go')
        for s in (a,b):
            s.native=s.policy.policy_segment(None,None,'go',s.slot,None,s._plan)
            s.origin=0
            self.assertEqual(next(s.native),s.pending.pop(0))  # Session.propose consumes both copies.
        a.discard()
        self.assertEqual(a.native.send(None),3)
        self.assertEqual(b.native.send(None),2)
        a.close()
        b.close()
        self.assertEqual(factory.slots,{0,1})


if __name__=='__main__':unittest.main()
