"""V2 with the forward primitive removed. The expert owns all translations."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

parent = Path(__file__).with_name('sol02.py')
spec = spec_from_file_location('heading_only_parent', parent)
v2 = module_from_spec(spec)
spec.loader.exec_module(v2)
base, MODEL, EFFORT = v2.base, v2.MODEL, v2.EFFORT

start = base.PROMPT.index('you may physically move')
end = base.PROMPT.index('Keep enough steps', start)
base.PROMPT = (base.PROMPT[:start] +
    'you may rotate in place to face the way back or align with a recognizable exit. '
    'Only the expert can move forward. L/R rotate 15 degrees. Inspect results, '
    'avoid repeating rotations. ' + base.PROMPT[end:])
move = next(tool for tool in base.TOOLS if tool['name']=='move')
move['description'] = move['description'].replace('actions F/L/R','rotations L/R')


class TurnsOnly(base.Alarm):
    def dispatch(self, name, args):
        if name == 'move' and set(base.text(args['actions']).upper()) - set('LR'):
            raise ValueError('Only L/R turns are available. Leave forward motion to the expert.')
        return super().dispatch(name, args)


base.Alarm = TurnsOnly


class SolEpisode(base.SolEpisode):
    version = 'M192-Codex-gpt-6.2-sol-high-compact-turns-only'
