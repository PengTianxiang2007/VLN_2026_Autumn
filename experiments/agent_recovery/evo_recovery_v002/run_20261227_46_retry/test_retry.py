"""Synthetic tests for schedule, feedback isolation and retry costs. No model or data read."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from retry import (feedback, allocation, controls, finish, state, folder, empty, hash_json, read, save,
                   lock_next, failure_mask, experience, update)
from score_retry import earliest, trial_schedule, adjusted, verify_round, aggregate, paired_episode


def attempt(ok, spl=0., metres=20):
    return dict(success=ok,spl=spl,metres=metres,start_m=10,
                steps=100,moves=2,takeovers=1,calls=25,seconds=10,command='FF',prefix='abc',trace='xyz')


def observed(selected,score=0):
    # Eight forward moves back to the detector after a 180 degree turn.
    seq = 'FFFFFFFF' + 'L'*12
    return dict(b=1, plan=seq, policy=hash_json(empty()),
                outcomes={'live':dict(actions='FL'+seq+selected,handback=len(seq)+2,success=score),
                          'diagnostic':dict(actions='FFS',handback=2,success=1-score)})


class RetryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dest = Path(temp.name)
        save(state(self.dest,0),empty())

    def store(self,k,e,row):
        p = folder(self.dest,k,e)
        p.mkdir(parents=True)
        save(p/'actions_only.json',feedback(row))
        save(p/'scored.json',row)
        return p

    def test_no_round_two_state_from_initial(self):
        self.assertIsNone(controls(self.dest,0))
        with self.assertRaises(FileNotFoundError):
            allocation(self.dest,1,['a','b'])
        with self.assertRaises(AssertionError):
            failure_mask(self.dest,0,[])

    def test_no_advance_until_last(self):
        self.store(0,'a',observed('F'*8))
        self.assertFalse(finish(self.dest,0,['a','b']))
        self.assertFalse(state(self.dest,1).exists())
        self.assertFalse((self.dest/'F0.json').exists())

    def test_only_live_actions(self):
        ids = ['a','b']
        first = self.store(0,'a',observed('F'*8))
        last = self.store(0,'b',observed('L'*9+'S',1))
        self.assertTrue(finish(self.dest,0,ids))
        verify_round(self.dest,0,ids)
        self.assertEqual(set(read(first/'actions_only.json')),{'after','correction'})
        self.assertEqual(read(first/'actions_only.json')['after'],'F'*8)
        self.assertEqual(read(last/'actions_only.json')['after'],'L'*9+'S')
        prior = read(state(self.dest,1))
        self.assertEqual(prior,[1]*12)
        self.assertEqual(controls(self.dest,1)['frozen'],15)
        # The update can be independently reproduced without any scores present.
        for p in (first,last):
            (p/'scored.json').unlink()
        self.assertEqual(lock_next(self.dest,0,ids),prior)

    def test_masks_and_last_round(self):
        ids = ['a','b','c']
        for e in ids:
            self.store(0,e,observed('L'*8+'S',int(e=='a')))
        self.assertTrue(finish(self.dest,0,ids))
        self.assertTrue(finish(self.dest,0,ids))
        verify_round(self.dest,0,ids)
        for e in ['b','c']:
            self.store(1,e,observed('L'*8+'S',int(e=='b')))
        self.assertTrue(finish(self.dest,1,ids[1:]))
        verify_round(self.dest,1,ids[1:])
        self.assertEqual(read(self.dest/'F1.json')['eids'],['c'])
        self.assertEqual(allocation(self.dest,2,ids),['b','c'])
        for e in ['b','c']:
            self.store(2,e,observed('F'*8))
        self.assertTrue(finish(self.dest,2,ids[1:]))
        self.assertTrue((self.dest/'complete.json').exists())
        self.assertFalse(state(self.dest,3).exists())

    def test_no_failures(self):
        self.store(0,'a',observed('S',1))
        for k,ids in enumerate([['a'],[],[]]):
            self.assertTrue(finish(self.dest,k,ids))
            verify_round(self.dest,k,ids)
        self.assertEqual(read(state(self.dest,2)),empty())

    def test_duplicate_evidence_not_reused(self):
        p = self.store(0,'a',observed('F'*8))
        self.assertTrue(finish(self.dest,0,['a']))
        save(p/'actions_only.json',feedback(observed('S')))
        with self.assertRaises(ValueError):
            finish(self.dest,0,['a'])

    def test_first_success_without_replacement(self):
        v = earliest([attempt(0),attempt(1,.5),attempt(1,1.,10)])
        self.assertEqual((v['at'],v['spl'],v['steps'],v['tries'],v['cost_spl']),(1,.5,200,2,.25))
        self.assertEqual((v['scheduled_steps'],v['post_success_steps'],v['scheduled_tries']),(300,100,3))
        f = earliest([attempt(0)]*3)
        self.assertEqual((f['at'],f['spl'],f['steps'],f['tries'],f['cost_spl']),(-1,0.,300,3,0.))

    def test_one_mask_applies_to_all(self):
        rounds = [dict(live=attempt(0)),dict(live=attempt(1,.5),ninety=attempt(0)),dict(arrival=attempt(1,.5))]
        full = trial_schedule(rounds,'ninety_arrival',2)
        restricted = trial_schedule(rounds,'ninety_arrival',2,True)
        self.assertEqual((earliest(full)['success'],earliest(restricted)['success']),(1,0))
        self.assertEqual(len(trial_schedule([dict(live=attempt(1,1.))],'live',2)),1)

    def test_primary_keeps_unswitched_and_successful_tasks(self):
        data = []
        for i in range(3):
            original = dict(outcomes={'native':dict(success=0,spl=0.),'initial':{}},aliases={})
            runs = [dict(live=attempt(int(i==0),float(i==0)))]
            if i:
                template = dict.fromkeys(['live',*['native','clear','initial','frozen','arrival','ninety']],attempt(0))
                runs.extend([template,dict(template,live=attempt(int(i==1),float(i==1)))])
            data.append(paired_episode(dict(eid=str(i),scene=str(i)),runs,original))
        result = aggregate(data)
        self.assertEqual(result['all']['live']['success'],2)
        self.assertEqual(result['contrasts']['frozen']['delta_sr'],1/3)
        self.assertEqual((result['all']['live']['tries'],result['all']['frozen']['tries']),(7,7))

    def test_no_projection_from_diagnostic(self):
        from selected import Selected, Turnback
        from unittest.mock import patch
        x = Selected.__new__(Selected)
        x.actions_file = self.dest/'view.json'
        row = observed('FLRS')
        with patch.object(Turnback,'_execute',side_effect=[row['outcomes']['live'],row['outcomes']['diagnostic']]):
            x._execute('live',row['plan'],None,1,None)
            self.assertEqual(read(x.actions_file),feedback(row))
            x._execute('native','A',None,1,None)
            self.assertEqual(read(x.actions_file),feedback(row))

    def test_every_stage_through_writer_and_scorer(self):
        from unittest.mock import patch
        from selected import run_trial
        from retry import ROOT
        from score_retry import audit_round
        sys.path.insert(0,str(ROOT/'tests'))
        from test_evo_resume import Expert,Example
        from test_evo_episodes import Detector

        class Sensor(Detector):
            def check(self, trace, seq, p, checks, job='monitor'):
                alarm = super().check(trace,seq,p,checks,job)
                if alarm:
                    checks[-1].update(score=12.,risk=10./3)
                return alarm
        class Failing(Example):
            def score(self):
                return dict(super().score(),success=0,spl=0.)
        class Flat:
            def replay(self,*args):
                return [(0,),(20,)]
            def geodesic(self,pos):
                return 10

        def history(exp,text,h,images):
            return exp.open(text,[i for i,_ in images],None)

        with patch('core.evo_turnback.controller.WithHistory',history),patch('core.evo_resume.anchor.visual_gap',return_value=1.):
            expert = Expert()
            costs,arms = [],[]
            meta = dict(block='open',eid='123',seed=100,scene='scene1',command='digest')
            ep = dict(instruction=dict(instruction_text=Example.instruction))
            for k in range(3):
                p = folder(self.dest,k,'123')
                p.mkdir(parents=True)
                run_trial(lambda _:Failing(),expert,Sensor(),read(state(self.dest,k)),k,'123',p,0,controls=controls(self.dest,k))
                self.assertEqual(expert.active,0)
                self.assertTrue(finish(self.dest,k,['123']))
                verify_round(self.dest,k,['123'])
                audit_round(self.dest,meta,k,ep,Flat(),costs,arms)
            self.assertEqual(len(costs),3)
            self.assertEqual(len(arms),15)
            self.assertEqual([r['rule'] for r in arms if r['arm']=='ninety'],[90,90])
            self.assertEqual([r['command_hash'] for r in arms],['digest']*15)
            self.assertGreater(costs[1]['prefix_replayed'],0)

    def test_adjusted(self):
        docs = {'a':{'p':.025},'b':{'p':.03}}
        adjusted(docs,'p')
        self.assertEqual([v['p_holm'] for v in docs.values()],[.05,.05])


if __name__ == '__main__':
    unittest.main()
