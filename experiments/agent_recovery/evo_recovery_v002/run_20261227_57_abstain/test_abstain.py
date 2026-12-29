"""Control and data-access contracts with unavailable counterfactuals."""
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from pathlib import Path
from io import BytesIO
import tarfile
import json
from protocol import rule
from assign import observed,prefix
from score import row,holm


class Tests(TestCase):
    def test_first_crossing(self):
        for x in ([],[2.54],[1,4],[float('nan')],[1,3,4,5]):
            with self.assertRaises(ValueError):rule.context(x)
        for x in ([4.],[4.,3.],[4.,2.54,3.],[0.,4.,4.]):
            self.assertEqual(rule.context(x),'other')
        self.assertEqual(rule.context([3,4,3]),'sustained')

    def test_count_channel(self):
        trial=rule.empty()
        self.assertEqual(rule.decision(trial,[3,4,3],True),'A')
        for bad in [('other','A',True),('other','V',2),('other','D',0),('other','A',1,1)]:
            with self.assertRaises(ValueError):rule.update(trial,[bad])
        for v in range(5):
            for a in range(5):
                for i in range(v+1):
                    for j in range(a+1):
                        u=[('sustained','A',int(k<j)) for k in range(a)]
                        u.extend(('sustained','V',int(k<i)) for k in range(v))
                        c=rule.update(trial,u)
                        self.assertEqual(rule.decision(c,[],False),'A')
                        self.assertEqual(rule.decision(c,[6,3],True),'A')
                        self.assertEqual(rule.decision(c,[4,4,4],True)=='V',
                            min(v,a)>=2 and (i+1)/(v+2)>(j+1)/(a+2))
        self.assertEqual(trial,rule.empty())

    def test_choose_one(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            commit=dict(prefix='f',t=4,b=1,choice='D',flip=False,pending=['left'])
            (p/'control').mkdir()
            c=p/'control/scored.json'
            q=p/'terminal.json'
            c.write_text(json.dumps(dict(block=0,seed=100,eid='s',
                         original=dict(success=1,prefix='f',matched=True,pending=['left']))))
            q.write_text('No alternate labels allowed')
            self.assertEqual(observed(p,commit,'A','s',0)[0],1)
            c.write_text('No native score access')
            q.write_text(json.dumps(dict(choice='V',context='still',success=0)))
            commit.update(flip=True,choice='V')
            self.assertEqual(observed(p,commit,'V','s',0)[0],0)

    def test_outcome_not_available(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/'scored.json').write_text('Locked evaluation')
            self.assertEqual(prefix(p),(None,None))
            c={'t':11,'b':2,'whole':'LLFFLL','pending':['forward']}
            (p/'commit.json').write_text(json.dumps(c))
            lock=dict(c,rewind=c['whole'],alarm=True,seed=100,
                      checks=[dict(t=11,risk=3.,score=3.,alarm=True)])
            del lock['whole']
            raw=json.dumps(lock).encode()
            with tarfile.open(p/'events-one.tar.gz','w:gz') as f:
                obj=tarfile.TarInfo('lock.json')
                obj.size=len(raw)
                f.addfile(obj,BytesIO(raw))
            self.assertEqual(prefix(p),(c,[3.]))

    def test_table(self):
        c=dict(block='r2r',scene='abc',seed=100,eid='e',alarm=True,feasible=True,cell='other',
               native='A',always='V',manual='A',pooled='V',selected='V')
        r=dict(c,t=23,b=4,alarm=1,physical=1,checks=4,monitor_seconds=1.2,retries=0,
              native=0,native_spl=0.,native_moves=0,native_elapsed='',native_steps=82,native_takeovers=0,
              arrival=1,arrival_spl=.4,arrival_moves=15,arrival_elapsed='1.25',arrival_steps=76,arrival_takeovers=1)
        out=row({k:str(v) for k,v in r.items()},c)
        self.assertEqual([out[k] for k in ('selected','manual','moves','takeovers')],[1,0,15,1])
        v={'native':dict(p_scene=.03,p_episode=.01),'always':dict(p_scene=.031,p_episode=.03)}
        holm(v)
        self.assertEqual(v['always']['p_scene_holm'],.06)
        self.assertEqual(v['always']['p_episode_holm'],.03)


if __name__=='__main__':main()
