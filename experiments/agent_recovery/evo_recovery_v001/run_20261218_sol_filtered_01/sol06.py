"""Sol02 with net commanded rotation on prior views. No coordinates or odometry."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

source=Path(__file__).resolve().parent.parent/'run_20261218_m192_sol_high_01/run.py'
spec=spec_from_file_location('compact_handoff',source)
base=module_from_spec(spec)
spec.loader.exec_module(base)
MODEL,EFFORT=base.MODEL,base.EFFORT
cue='Compare actual candidate actions with visible evidence.'
assert base.PROMPT.count(cue)==1
base.PROMPT=base.PROMPT.replace(cue,'''For an edited command, give StreamVLN one short corrective clause, then the remaining
original route. Make the last clause state exactly where to stop, distinguishing that spot
from nearby landmarks. Omit explanations and extra conditions. '''+cue)

def net_turn(rows):
    steps = sum((r['executed']=='left') - (r['executed']=='right') for r in rows) % 24
    if steps in (0, 12):
        return f'{steps*15} degrees'
    side = 'left' if steps < 12 else 'right'
    return f'{min(steps,24-steps)*15} degrees {side}'


class Angles(base.Alarm):
    def images(self, ids):
        pictures = super().images(ids)
        result = []
        for i, (label, path) in zip(sorted(set(ids)), pictures):
            if i < self.t.frame:
                turn = net_turn(self.t.rows[i+1:self.t.frame+1])
                label += f' (net commanded turn from this view to current heading is {turn}, displacement unknown)'
            result.append((label, path))
        return result


base.Alarm = Angles


class SolEpisode(base.SolEpisode):
    version = 'M192-Codex-gpt-6.2-sol-high-compact-turn-label'
