import unittest
from core.route_ablation_review import uniform_frames, node


class RouteAblationTest(unittest.TestCase):
    def test_leaf_controller_without_children(self):
        from types import SimpleNamespace
        import numpy as np
        from core.route_ablation_sim import reset_controllers
        leaf=SimpleNamespace(sub_controllers=None,_old_policy_obs=np.ones(4),_apply_times_left=3)
        parent=SimpleNamespace(sub_controllers=[leaf],current_steps=12,current_action=1)
        robot=SimpleNamespace(controllers={'move':parent,'shared':leaf},current_action={'move':[1]})
        reset_controllers(robot)
        self.assertEqual(parent.current_steps,0)
        self.assertIsNone(robot.current_action)
        self.assertFalse(leaf._old_policy_obs.any())
        self.assertEqual(leaf._apply_times_left,0)

    def test_matched_count_and_availability(self):
        for terminal in (7,20,100):
            for count in range(min(terminal-5,10)+1):
                frames=uniform_frames(count,terminal)
                self.assertEqual(len(frames),count)
                self.assertEqual(frames,sorted(set(frames)))
                self.assertTrue(all(f+5<terminal for f in frames))

    def test_impossible_count_is_not_silently_reduced(self):
        with self.assertRaises(ValueError):uniform_frames(3,7)

    def test_node_window_is_available_and_terminal_separate(self):
        fronts=[{'native_front':{'image':f'{i}.png','sha256':str(i)}} for i in range(11)]
        first=node(1,'U01',0,fronts)
        self.assertTrue(first['images'][0]['missing'])
        self.assertEqual(first['ready_at_frame'],5)
        end=node(1,'END',10,fronts,terminal=True)
        self.assertEqual([r['frame'] for r in end['images']],[10])
        self.assertEqual(end['ready_at_frame'],10)


if __name__=='__main__':unittest.main()
