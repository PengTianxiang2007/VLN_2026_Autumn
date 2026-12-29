"""Test the actual file life cycle through the public controller without weights."""
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from test_evo_resume import Example
from core.evo_expiry import ExpiringNav, expiry
from core.evo_recovery_nav import EvoRecoveryNav
from core.evo_turnback.choice import empty
from core.evo_handoff.stream import sample_before


class World(Example):
    def image(self):
        from PIL import Image
        return Image.new('RGB',(24,24),((len(self.moves)*5)%256,len(self.moves)//256,91))


class Navigator:
    name='streamvln'
    isolate=staticmethod(nullcontext)
    def open(self,text,history,trace):
        def propose(obs,frame):
            return dict(instruction=text,actions=['forward'],frames=history+[frame],generated=True)
        return SimpleNamespace(close=lambda:None,propose=propose)


class Judge:
    def __init__(self,alert):
        self.alert=alert
    def check(self,trace,seq,p,checks):
        t=trace.frame
        alarm=t==self.alert
        for i in {t,*(sample_before(t) if t else [])}:
            assert trace.image(i).is_file()
        checks.append(dict(t=t,risk=5. if alarm else -1.))
        return alarm


class Expiry(unittest.TestCase):
    def test_all_boundaries(self):
        self.assertEqual(sorted(i for tick in expiry() for i in tick),list(range(500)))
        for budget in [1,5,8,9,10,68,108,500]:
            live=set()
            for t,drop in enumerate(expiry(budget)):
                self.assertLessEqual(set(drop),live)
                live-=set(drop)
                live.add(t)
                if t==budget:
                    self.assertEqual(live,{t})
                    break
                future={i for h in range(max(t,1),budget) for i in sample_before(h) if i<=t}
                want=future|set(range(max(0,t-64),t+1))
                self.assertEqual(want,live)

    def test_no_removal_in_reused_directory(self):
        with TemporaryDirectory() as name:
            p=Path(name)
            (p/'rgb').mkdir()
            a=p/'rgb/0000.png'
            a.write_text('prior')
            with self.assertRaises(FileExistsError):
                ExpiringNav(p,World(),Navigator(),Judge(None))
            self.assertEqual(a.read_text(),'prior')

    def test_png_lifetime_and_byte_equivalence(self):
        bank=empty()
        for q in bank.values():
            q.update(history=[6,6],original=[1,6])
        def history(nav,text,h,images):
            for i,image in images:
                self.assertEqual(image.getpixel((0,0)),((5*i)%256,i//256,91))
            return nav.open(text,[i for i,_ in images],None)
        for alert in (0,10,380,499,None):
            with self.subTest(alert=alert),TemporaryDirectory() as root,patch('core.evo_handback.WithHistory',history):
                snapshots=[]
                for engine in (EvoRecoveryNav, ExpiringNav):
                    p=Path(root)/engine.__name__
                    r=engine(p,World(),Navigator(),Judge(alert)).run(bank)
                    q=r['live']
                    snapshots.append({k:v for k,v in q.items() if k!='elapsed'})
                self.assertEqual(snapshots[0],snapshots[1])
                if alert in (10,380):
                    self.assertTrue(q['moves'])
                    self.assertEqual(q['source_frames'],sample_before(q['handback']))
                if alert in (380,499,None):
                    self.assertEqual(r['scratch_png']['peak'],286)
                self.assertFalse(any((p/'rgb').iterdir()))


if __name__=='__main__':unittest.main()
