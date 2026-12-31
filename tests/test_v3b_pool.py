"""Exercise the live scheduling boundary with hand-scripted CPU services."""
from contextlib import contextmanager, ExitStack
import json
import os
import random
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from core.evo_recovery.experts import StreamSession, proposal
from core.seeding import episode_seed
from scripts.v3b_pool.agents import PooledAgent, rate_signal
from scripts.v3b_pool.broker import Broker, connect, publish, MAX_CODEX
from scripts.v3b_pool.sessions import Navigation, PooledEpisode, Resident, reader as remote_reader
from test_branch_recovery import RGBWorld, reader, choice, handoff
from test_evo_recovery import cfg


class Route(RGBWorld):
    def __init__(self):
        self.env = SimpleNamespace(sim=SimpleNamespace(get_agent_state=lambda:SimpleNamespace(position=[1,2,3])))

    def reset(self):
        super().reset()
        self.obs = {'rgb':0}

    def step(self, action):
        self.obs = self.obs['rgb']
        super().step(action)
        self.obs = {'rgb':self.obs}

    def image(self):
        from PIL import Image
        return Image.new('RGB',(4,4),(self.obs['rgb'],10,20))


class FakeFactory:
    name = 'asenavln'

    def __init__(self):
        self.opened = []

    def open(self, command, history, trace):
        self.opened.append(command)
        class Session:
            def propose(self, obs, frame):
                assert obs['rgb']==frame
                return proposal([0] if frame>=3 else [1],command,[frame],True,stop_source='native')
            def close(self):
                pass
        return Session()


def ask(trace, job, frames, data, system, **kw):
    result = reader(trace,job,frames,data,system,**kw)
    trace.event('inference',job=job,frame=trace.frame,elapsed=0,**result)
    return result


class TestPool(TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.tmp = Path(self.stack.enter_context(TemporaryDirectory(dir='/tmp')))
        (self.tmp/'key').write_bytes(os.urandom(32))
        self.pool = Broker(self.tmp)

    def exercise(self, verdict):
        pool, folder = self.pool, self.tmp
        a,b = FakeFactory(),FakeFactory()
        a1,a2,_ = pool.join('one','asena')
        pool.join('two','asena')
        self.stack.enter_context(publish(folder,'broker',pool))
        self.stack.enter_context(publish(folder,'one',Resident(a,ask)))
        self.stack.enter_context(publish(folder,'two',Resident(b,ask)))
        broker = connect(folder,'broker')
        nav = Navigation('asenavln',broker,a1,folder,'A')
        nav.reserve(False)
        test, world, stages = self, Route(), []
        class API:
            def read(self): pass
            def start(self, tools): return 'one_alarm'
            def release(self, thread): test.assertEqual(thread,'one_alarm')
            def turn(self, thread, parts, stage, dest, tool):
                stages.append(stage)
                test.assertEqual(thread,'one_alarm')
                if stage=='review':
                    test.assertEqual(pool.leases,{'one':a1})
                    test.assertTrue(tool('observe',dict(frames=[1,3]),'observe')['success'])
                    return verdict
                if stage=='select':
                    test.assertNotIn(a1,pool.leases.values())
                    test.assertEqual(broker.acquire(a2,'B',False),'one')
                    test.assertTrue(tool('turn',dict(direction='right',count=2),'turn')['success'])
                    test.assertTrue(tool(*choice('takeover','hidden',1),'choice')['success'])
                if stage=='execute':
                    test.assertTrue(tool('forward',dict(count=1),'forward')['success'])
                    test.assertTrue(tool(*handoff(6,True),'end')['success'])
                return ''
        @contextmanager
        def launch(*args,**kwargs):
            yield API()
        work = folder/'attempt'
        work.mkdir()
        agent = PooledAgent(work,dict(base='b',review='r',select='s',execute='e'),broker,a1)
        with patch('scripts.v3b_pool.agents.server',launch):
            ep = PooledEpisode(work,world,nav,remote_reader(connect(folder,'one')),agent,
                               cfg(budget=30,max_interventions=3))
            result = ep.run()
        self.assertFalse(pool.active)
        self.assertEqual(result['steps'],len(world.actions))
        self.assertEqual(a.opened,[world.instruction])
        if verdict=='false_alarm':
            self.assertEqual(stages,['review'])
            self.assertEqual(world.actions,[1,1,1,0])
            self.assertFalse(b.opened)
            self.assertNotIn('yield_for_recovery',pool.counts)
        else:
            self.assertEqual(stages,['review','select','execute'])
            self.assertEqual(world.actions,[1,1,1,3,3,1,0])
            handback = json.loads((work/'alarm-001/handoff.json').read_text())
            self.assertEqual(b.opened,[handback['instruction']])
            self.assertEqual(pool.leases,{'one':a2})
            self.assertEqual(pool.counts['resume'],1)
            self.assertEqual(result['takeovers'],1)
            broker.release(a2,'one',False)
        self.assertFalse(pool.leases)

    def test_release_preserves_pending_stop(self):
        self.exercise('false_alarm')

    def test_live_world_resumes_on_another_resident(self):
        self.exercise('uncertain')

    def test_stream_prompt_rng_follows_episode_through_rpc_and_retry(self):
        class Stream:
            name = 'streamvln'

            def open(self, *args):
                def propose(obs, frame):
                    return self.env.stream_prompt_rng.choice(range(7))
                return SimpleNamespace(propose=propose, close=lambda:None)

        for tag in ('one', 'two'):
            self.stack.enter_context(publish(self.tmp, tag, Resident(Stream(), ask)))
            self.pool.join(tag, 'stream')
        trace = SimpleNamespace(frame=0, root=self.tmp, event=lambda *a, **kw:None)
        obs = dict(rgb=None, depth=None, gps=None, compass=None)
        state = SimpleNamespace(position=None, rotation=None)
        def start(eid, lane):
            nav = Navigation('streamvln', self.pool, lane, self.tmp, eid, seed=23)
            nav.env = SimpleNamespace(sim=SimpleNamespace(get_agent_state=lambda:state))
            nav.reserve(False)
            return nav, nav.open('go', [], trace)

        nav, first = start('A', 'one.0')
        draws = [first.propose(obs, i) for i in range(3)]
        first.close(recovery=True)
        _, other = start('B', 'one.1')
        self.assertEqual(first.tag, other.tag)
        for i in range(11):
            other.propose(obs, i)
        resumed = nav.open('new instruction', [], trace)
        self.assertNotEqual(first.tag, resumed.tag)
        draws.extend(resumed.propose(obs, i) for i in range(3, 10))
        resumed.close()
        other.close()

        expected = random.Random(episode_seed(23, 'A'))
        self.assertEqual(draws, [expected.choice(range(7)) for _ in draws])
        _, retry = start('A', 'two.0')
        self.assertEqual(draws, [retry.propose(obs, i) for i in range(10)])
        retry.close()

    def test_stream_handback_reanchors_sensors_and_preserves_global_frames(self):
        import numpy as np
        try:
            import quaternion
            from habitat_sim.utils.common import quat_to_coeffs
        except ImportError:
            self.skipTest('StreamVLN simulator environment required')
        state = SimpleNamespace(position=np.array([1.,2.,3.]),rotation=np.quaternion(1,0,0,0))
        observed = []
        def sensors(*, observations, episode, task):
            self.assertEqual(episode.start_position, [1.,2.,3.])
            self.assertEqual(episode.start_rotation, quat_to_coeffs(state.rotation).tolist())
            return dict(gps=[0,0],compass=[0])
        def segment(env, obs, instruction, slot, intrinsic, *, on_plan):
            observed.append((obs['gps'],obs['compass'],instruction,env.sim.get_agent_state().position.tolist()))
            on_plan(0,[0],[1],'forward')
            yield 1
        policy = SimpleNamespace(model=SimpleNamespace(reset_for_env=lambda n:None),
                                 get_intrinsic_matrix=lambda cfg:None, policy_segment=segment,
                                 sim_sensors_config=SimpleNamespace(rgb_sensor=None))
        factory = SimpleNamespace(name='streamvln',policy=policy,slots={0})
        factory.open = lambda text,history,trace:StreamSession(factory,text)
        svc = Resident(factory,ask)
        self.stack.enter_context(publish(self.tmp,'stream',svc))
        lane = self.pool.join('stream','stream')[0]
        nav = Navigation('streamvln',self.pool,lane,self.tmp,'A')
        original = SimpleNamespace(start_position=[8.,9.,10.])
        nav.env = SimpleNamespace(sim=SimpleNamespace(get_agent_state=lambda:state),
                                  current_episode=original,task=SimpleNamespace(
                                      sensor_suite=SimpleNamespace(get_observations=sensors)))
        trace = SimpleNamespace(frame=81,root=self.tmp,event=lambda *a,**kw:None)
        session = nav.open('Resume',[],trace)
        plan = session.propose(dict(rgb=np.zeros((2,2,3)),depth=np.ones((2,2)),gps=[6,4],compass=[1]),81)
        session.close()
        self.assertEqual(observed,[([0,0],[0],'Resume',[1.,2.,3.])])
        self.assertEqual(original.start_position,[8.,9.,10.])
        self.assertEqual(plan['frames'],[81])
        self.assertEqual(factory.slots,{0})

    def test_priority_and_cross_expert_isolation(self):
        pool = self.pool
        a,b,c = pool.join('aa','stream')
        pool.join('bb','asena')
        self.assertEqual(pool.acquire(a,'A',False),'aa')
        acquired = []
        def take(lane,resume):
            tag = pool.acquire(lane,lane,resume)
            acquired.append((lane,tag))
            pool.release(lane,tag,False)
        jobs = []
        for lane,resume in ((b,False),(c,True)):
            t = Thread(target=take,args=(lane,resume),daemon=True)
            t.start()
            jobs.append(t)
            with pool.cv:
                self.assertTrue(pool.cv.wait_for(lambda:len(pool.queue['stream'])==len(jobs),timeout=1))
        pool.release(a,'aa',True)
        for job in jobs:job.join(timeout=2)
        self.assertEqual(acquired,[(c,'aa'),(b,'aa')])

    def test_cap_and_rate_signals(self):
        pool = self.pool
        lanes = [lane for i in range(4) for lane in pool.join(str(i),'same')]
        self.assertEqual(len(lanes),MAX_CODEX)
        for lane in lanes:pool.enter(lane)
        self.assertEqual(pool.peak,10)
        self.assertEqual(rate_signal({'params':{'turn':{'error':{'message':'HTTP 429'}}}}),'429')
        self.assertIsNone(rate_signal({'params':{'item':{'text':'429 tokens'}}}))
        self.assertIsNone(rate_signal({'error':{'message':'stream timed out'}}))
        pool.throttle(lanes[0],'429')
        self.assertEqual(pool.limit,5)
        self.assertEqual(len(pool.active),10)
        for lane in lanes:pool.leave(lane)
        pool.cooldown = 0
        pool.last_change -= 301
        pool.enter(lanes[0])
        pool.turn(lanes[0],'review',1,9.9,1)
        self.assertEqual(pool.limit,6)
        pool.leave(lanes[0])
        self.assertEqual(json.loads((self.tmp/'concurrency.json').read_text())['active'],0)
