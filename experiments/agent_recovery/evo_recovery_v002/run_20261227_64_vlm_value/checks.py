"""Small boundary tests and a replay of one accepted STOP and one genuine M192 alarm."""
import tempfile
from pathlib import Path
import unittest
from prepare import read,events,OUT,D
from mechanical import invert,slots,MatchedReader,LiveMonitor
from core.evo_recovery.memory import Trace

def history(t,ok=None):
    a=[] if ok is None else [dict(end=ok,stop=False,verdict='ok')]
    return a+[dict(end=t,stop=True,verdict='off')]

class Checks(unittest.TestCase):
    def test_translation(self):
        q=['forward']*18
        b,m,n=invert(q,history(18),set(),24)
        self.assertEqual((b,m,n),(0,['left']*12+['forward']*12,18))
        self.assertEqual(invert(q,history(18,12),{14,17},24),(12,['left']*12+['forward']*4,4))
        self.assertEqual(invert(q,history(18),set(),12)[1],[])
        self.assertEqual(invert(['left','right','left'],history(3),set(),1)[1],['right'])
        self.assertEqual(invert(q,history(18),set(),0)[1],[])
    def test_history(self):
        self.assertEqual(slots('C',80),list(range(0,80,10)))
        self.assertFalse(slots('C',0))
        self.assertFalse(slots('B',80))
        self.assertLess(max(slots('C',2)),2)
    def verify_tape(self,e,alarm):
        recorded=events(D/'episodes'/('episode-'+e))
        tape=read(OUT/'tapes'/(e+'.json'))
        reader=MatchedReader(tape,None,{})
        with tempfile.TemporaryDirectory(dir='/tmp') as f:
            t=Trace(Path(f)/'tmp',500,thumbnails=False)
            mon=LiveMonitor(t,next(r['plan']['instruction'] for r in recorded if r['kind']=='proposal'),reader)
            fired=False
            for r in recorded:
                if r['kind']=='observation':
                    t.rows.append(r)
                    # Raw pixels are checked against both archives in prepare and against live frames in collect.
                    reader.images+=1
                if r['kind']=='proposal':
                    reader.proposal(t,r['plan'])
                    if mon.check(r['plan']):
                        fired=True
                        break
            self.assertEqual(fired,alarm)
            reader.finish(t,tape['prefix'])
            self.assertEqual(reader.audit()['post_live'],0)
    def test_clear(self):self.verify_tape('11',False)
    def test_alarm(self):self.verify_tape('190',True)
    def test_bad_request(self):
        tape=read(OUT/'tapes/11.json')
        r=MatchedReader(tape,None,{})
        q=tape['requests'][0]
        loc=type('T',(),{'frame':q['frame']})()
        r.images=r.proposals=loc.frame+1
        with self.assertRaises(AssertionError):
            r(loc,q['job'],q['frames'],{'different':True},'')
        self.assertEqual(r.request_count,0)

if __name__=='__main__':unittest.main()
