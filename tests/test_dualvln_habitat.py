"""No simulator or GPU is started. The optional integration test reads the real splits."""
from importlib.util import find_spec
from math import pi
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from backbone.dualvln.habitat import Navigation, cohort
from core.paths import resource_root


class DualViews(unittest.TestCase):
    def test_two_views_keep_global_frame_and_release_once(self):
        broker, remote = Mock(), Mock()
        broker.acquire.return_value = 'resident'
        nav = Navigation('dualvln', broker, 'lane', None, '11')
        nav.lookup = Mock(return_value=remote)
        nav.env = Mock()
        nav.env.sim.get_agent_state.return_value.position = [0, 1, 0]
        trace = SimpleNamespace(frame=23, root='case', event=Mock())
        nav.reserve(False)
        session = nav.open('Go ahead.', [], trace)
        session.propose(dict(rgb=1, rgb_down=2, depth=3), 24)
        token = ('lane', 'case', 23)
        remote.open.assert_called_once_with(token, 'dualvln', 'Go ahead.')
        remote.propose.assert_called_once_with(token, {'rgb': 1, 'rgb_down': 2}, [0, 1, 0], None, 24)
        nav.env.step.assert_not_called()
        session.close(recovery=True)
        session.close()
        broker.release.assert_called_once_with('lane', 'resident', True)
        remote.close.assert_called_once_with(token)
        with self.assertRaises(RuntimeError):
            session.propose({}, 25)
        nav.open('Next goal.', [], trace).close()
        broker.acquire.assert_called_with('lane', '11', True)

    @unittest.skipUnless(find_spec('habitat') and (resource_root() / 'assets/StreamVLN/mp3d').is_dir(),
                         'requires local Habitat and VLN assets')
    def test_cohorts_and_cpu_sensor_specs(self):
        from habitat.core.registry import registry
        from habitat.core.simulator import SensorSuite
        from habitat.sims.habitat_simulator.habitat_simulator import HabitatSim

        for name, ids in [('opennav100', ['11', '7']), ('r2r', ['2', '1']), ('rxr', ['4'])]:
            cfg, ds = cohort(SimpleNamespace(benchmark=name, ids=ids, seed=100, budget=500))
            self.assertEqual([str(e.episode_id) for e in ds.episodes], ids)
            h = cfg.habitat
            self.assertEqual(h.environment.max_episode_steps, 500)
            self.assertEqual(list(h.task.actions), ['stop', 'move_forward', 'turn_left', 'turn_right'])
            sensors = h.simulator.agents.main_agent.sim_sensors.values()
            suite = SensorSuite([registry.get_sensor(s.type)(s) for s in sensors])
            specs = HabitatSim.create_sim_config(SimpleNamespace(habitat_config=h.simulator), suite)
            views = {v.uuid: v for v in specs.agents[0].sensor_specifications}
            self.assertEqual(set(views), {'rgb', 'rgb_down'})
            self.assertEqual(list(views['rgb'].position), list(views['rgb_down'].position))
            self.assertAlmostEqual(views['rgb'].orientation[0], 0.)
            self.assertAlmostEqual(views['rgb_down'].orientation[0], -pi/6)
            for v in views.values():
                self.assertEqual(list(v.resolution), [480, 640])
                self.assertAlmostEqual(float(v.hfov), 79.0, places=4)


if __name__ == '__main__':
    unittest.main()
