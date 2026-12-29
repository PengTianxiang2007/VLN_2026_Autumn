"""Exercise the two removed capabilities with the existing CPU simulator double."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import sol03
import sol04

sys.path.insert(0, str(sol03.base.ROOT/'tests'))
from test_m192_recovery import World, Expert, Responses, cfg


def check(module, option):
    def agent(folder, prompt, tools, call, done, **kwargs):
        names = {t['name'] for t in tools}
        state, _ = call('observe', dict(frames=[]))
        assert state['pending_A'] == ['stop'] and state['frame'] == 3
        command = 'Next door. Stop.'
        data = dict(target='door', reason='door', choice=option)
        if module is sol03:
            assert 'move' not in names and state['external_left'] == 0
            try:
                call('move', dict(frame=3, actions='F', expect='door'))
            except ValueError:
                pass
            else:
                raise AssertionError('stationary variant moved')
            if option == 'C':
                data['choice'] = call('probe', dict(instruction=command))[0]['choice']
        else:
            assert 'probe' not in names and 'probe' not in prompt
            if option == 'E':
                state, _ = call('move', dict(frame=3, actions='R', expect='door'))
                assert state['pending_A'] is None and state['frame'] == 4
                data['choice'] = 'C'
            data['instruction'] = command if option != 'A' else ''
        call('handoff', dict(data, frame=state['frame'], evidence=state['frame']))
        assert done()

    with TemporaryDirectory() as tmp, patch.object(module.base, 'run_codex', agent):
        world = World()
        result = module.SolEpisode(Path(tmp), world, Expert(), Responses([]), None,
                                   cfg(max_interventions=3)).run()
        assert result['decisions'][0]['option'] == option
        assert result['probes'] == int(module is sol03 and option == 'C')
        assert world.actions == dict(A=[1,1,1,0], C=[1,1,1,1,0], E=[1,1,1,3,1,0])[option]
        print(module.__name__, option, world.actions)


if __name__ == '__main__':
    for name in ('A', 'C'):
        check(sol03, name)
    for name in ('A', 'C', 'E'):
        check(sol04, name)
