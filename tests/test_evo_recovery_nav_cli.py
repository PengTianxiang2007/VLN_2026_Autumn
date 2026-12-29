"""One update channel per run, using only the data available after the final commitment."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from scripts import evo_recovery_nav as cli

from scripts.evo_recovery_nav import evolve, hash_json, location, read, save, setting, state


class PublicEntry(unittest.TestCase):
    def test_distributed_state_has_provenance_and_custom_state_remains_explicit(self):
        for name,controller in (('G4.json','angle'),('release_G4.json','release'),
                                ('interface_G4.json','interface')):
            with TemporaryDirectory() as temp, patch.object(cli,'DEFAULT',Path(temp)/'G4.json'):
                path=Path(temp)/name
                empty=state('zero',controller)
                save(path,empty)
                with self.assertRaises(FileNotFoundError):state(None,controller)
                meta=path.with_suffix('.source.json')
                save(meta,dict(source=cli.SOURCES[controller],state=name,
                               sha256=cli.digest(path),policy=hash_json(empty)))
                self.assertEqual(state(None,controller),empty)
                if controller=='angle':empty[0]=2
                elif controller=='interface':empty['turned']['original']=[1,3]
                else:empty['still']['V']=[1,3]
                save(path,empty)
                with self.assertRaises(ValueError):state(None,controller)
                self.assertEqual(state(path,controller),empty)

    def test_exclusive_feedback_and_unchanged_input(self):
        for controller in ('angle','release','interface'):
            bank=state('zero',controller)
            with TemporaryDirectory() as t, redirect_stdout(StringIO()):
                root=Path(t)
                ep=location(root,'x')
                ep.mkdir(parents=True)
                info=dict(controller=controller,state=bank,episodes=['x'],policy=hash_json(bank),controls=None)
                save(root/'launch.json',dict(protocol=info))
                if controller=='angle':
                    save(ep/'actions_only.json',dict(correction='FFFFFFLLLLLLLLLLLL',after='FFFF'))
                elif controller=='interface':
                    save(ep/'terminal.json',dict(context='straight',choice='history',success=1))
                else:
                    save(ep/'terminal.json',dict(context='still',choice='V',success=1))
                with self.assertRaises(RuntimeError):evolve(root)
                # Completion is a file marker. Decoding this file would be an evaluation leak.
                (ep/'scored.json').write_text('No scores here')
                evolve(root)
                new=state(root/'next.json',controller)
                self.assertEqual(read(root/'launch.json')['protocol']['state'],bank)
                self.assertEqual(setting(new)['controller'],controller)
                if controller=='release':
                    self.assertEqual(new['still']['V'],[1,1])
                    self.assertEqual(new['still']['D'],[0,0])
                    with self.assertRaises(ValueError):state(root/'next.json','angle')
                elif controller=='interface':
                    self.assertEqual(new['straight']['history'],[1,1])
                    self.assertEqual(new['straight']['original'],[0,0])
                    self.assertEqual(new['turned'],bank['turned'])
                    with self.assertRaises(ValueError):state(root/'next.json','release')
                    save(ep/'terminal.json',dict(context='straight',choice='history',success=1,id='x'))
                    with self.assertRaises(ValueError):evolve(root)
                else:
                    self.assertTrue(any(new))
                    with self.assertRaises(ValueError):state(root/'next.json','release')


if __name__=='__main__':unittest.main()
