"""Budget, STOP ownership and evidence in the M192 control path."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from test_evo_recovery import World, Expert, Picture, cfg
from types import SimpleNamespace
from core.evo_recovery.m192_async import AsyncEpisode
from core.evo_recovery.m192_control import Recovery, RecoveryEpisode


class Responses:
    def __init__(self, choices, *, reference=-1, valid=True):
        self.choices, self.reference, self.valid = iter(choices), reference, valid
        self.requests = []

    def __call__(self, trace, job, frames, data, system, **fmt):
        self.requests.append((job, frames, data))
        assert frames==sorted(set(frames)) and frames[-1]==trace.frame and len(frames)<=8
        assert not {'success','episode_id','scene','budget','position','distance'}.intersection(data)
        if job=='initial':
            assert data['proposed_stop']
            ans=dict(fact='still outside', cuts=[3,4], verdict='off',
                evidence=frames[-1], forks=[], proof=[])
        elif job=='review':
            ans=dict(fact='door ahead',evidence=frames[-1],goal=1,kind='route',
                     test='go through doorway',resume='Next door. Stop.',reference=self.reference)
        elif job=='choose':
            option=next(self.choices)
            assert option in data['allowed']
            ans=dict(cue='door ahead', valid=self.valid, choice=option, effect='face doorway',
                     evidence=frames[-1])
        elif job=='stop':
            ans='B'
        else:
            raise AssertionError(job)
        return dict(frames=frames,data=data,answer=ans)


class Handoff(unittest.TestCase):
    def episode(self, reader, expert=None, *, episode=RecoveryEpisode, **kw):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        w=World()
        root=Path(tmp.name)
        with patch.object(Picture,'resize',side_effect=AssertionError('no image matching')):
            r=episode(root,w,expert or Expert(),reader,None,cfg(**kw)).run()
        m=json.loads((root/'memory.json').read_text())
        self.assertIn('spatiotemporal',m)
        self.assertTrue({'temporal','spatial'}.isdisjoint(m))
        return r,m,w.actions

    def test_release_keeps_queue_and_stop(self):
        a=Responses(['A'])
        r,m,commands=self.episode(a)
        self.assertEqual(commands,[1,1,1,0])
        self.assertEqual((r['probes'],r['takeovers'],r['external_moves']),(2,0,0))
        self.assertEqual(m['handoffs'],[])
        self.assertEqual(r['decisions'][0]['discarded'],[])

    def test_rewrite_resumes_goals_and_global_clock(self):
        r,m,commands=self.episode(Responses(['C']))
        self.assertEqual(commands,[1,1,1,1,0])
        self.assertEqual((r['takeovers'], r['zero_move']),(1,1))
        self.assertEqual([x['end'] for x in m['spatiotemporal']],[3,4])
        self.assertEqual(m['progress']['instruction'],World.instruction)
        d=r['decisions'][0]
        self.assertEqual(d['expert_input']['instruction'],'Next door. Stop.')
        self.assertEqual((d['effective_at'],d['handoff_at'],d['until']),(3,3,5))

    def test_physical_movement_and_resumed_stop_share_budget(self):
        a=Responses(['R','C'])
        r,m,commands=self.episode(a,budget=6)
        self.assertEqual(commands,[1,1,1,3,1,0])
        d=r['decisions'][0]
        self.assertEqual((d['option'],d['handoff_option'],d['handoff_at']),('E','C',4))
        self.assertEqual((r['external_moves'],r['takeovers'],r['steps']),(1,1,6))
        after=[data for job,_,data in a.requests if job=='choose'][-1]
        self.assertNotIn('A',after['allowed'])
        self.assertEqual(after['external_since_alarm'],'R')
        self.assertEqual(m['spatiotemporal'][-1]['executed'],'RF')
        self.assertEqual(d['target']['span'],'Pass the door.')

    def test_ineffectual_stop_restart_keeps_primary_stop(self):
        r,_,commands=self.episode(Responses(['B']))
        self.assertEqual((commands,r['takeovers']),([1,1,1,0],0))

    def test_unsupported_history_and_invalid_edit(self):
        a=Responses(['C'],reference=0,valid=False)
        expert=Expert()
        expert.name='streamvln'
        expert.options=('B','C')
        r,_,commands=self.episode(a,expert,max_moves=0)
        self.assertEqual(commands,[1,1,1,0])
        self.assertEqual(a.requests[-1][-1]['allowed'],['A','B','C'])
        self.assertEqual(r['takeovers'],0)

    def test_asena_history_only_from_displayed_frames(self):
        r,_,_=self.episode(Responses(['D'],reference=0))
        self.assertEqual(r['decisions'][0]['expert_input']['history'],[0])
        r,_,_=self.episode(Responses(['A'],reference=77))
        self.assertEqual(r['probes'],2)

    def test_repeat_warning_leaves_pending_plan_but_reviews_stop(self):
        log=[]
        t=SimpleNamespace(frame=24, event=lambda *a,**kw:log.append(kw))
        last=dict(stop=False, alarm=True, views=[12,24])
        m=dict(temporal=[dict(alarm=True),last],progress=dict(arrival=dict(stage='C'),goals=['Enter.'] ))
        control=Recovery(SimpleNamespace(trace=t,memory=m), None, None, 0)
        self.assertTrue(control.lock({},[])['release'])
        self.assertEqual(log[-1]['reason'],'same_unresolved_alert')
        last['stop']=True
        answer=dict(goal=1,kind='route',test='cross',fact='still outside',evidence=24)
        with patch.object(control,'_review',return_value=(answer,last['views'],True)):
            self.assertFalse(control.lock({},[])['release'])

    def test_no_intervention_still_checks_terminal(self):
        a=Responses([])
        r,_,commands=self.episode(a,max_interventions=0)
        self.assertEqual(commands,[1,1,1,0])
        self.assertEqual([q[0] for q in a.requests],['initial'])
        self.assertFalse(r['decisions'])

    def test_async_early_stop_waits_for_current_verdict(self):
        for verdict in ('ok','unclear','off'):
            with self.subTest(verdict=verdict):
                replies=Responses(['C'])
                def read(*args,**kwargs):
                    result=replies(*args,**kwargs)
                    if args[1]=='initial':
                        result['answer']['verdict']=verdict
                    return result
                r,_,actions=self.episode(read,episode=AsyncEpisode)
                if verdict=='off':
                    self.assertEqual(actions,[1,1,1,1,0])
                    self.assertEqual([q[0] for q in replies.requests],['initial','review','choose','stop'])
                    self.assertEqual(r['decisions'][0]['effective_at'],3)
                else:
                    self.assertEqual(actions,[1,1,1,0])
                    self.assertFalse(r['decisions'])
                    self.assertEqual(len(replies.requests),1)

    def test_async_failed_review_does_not_execute_stop(self):
        def fail(*args,**kwargs):
            raise TimeoutError('STOP review failed')
        with TemporaryDirectory() as tmp:
            world=World()
            with self.assertRaisesRegex(TimeoutError,'STOP review failed'):
                AsyncEpisode(Path(tmp),world,Expert(),fail,None,cfg()).run()
            self.assertEqual(world.actions,[1,1,1])
