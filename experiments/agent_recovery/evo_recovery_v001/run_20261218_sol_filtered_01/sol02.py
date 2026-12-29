"""Keep the Sol tools and decisions intact. Test shorter, goal-faithful handoff wording."""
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

class SolEpisode(base.SolEpisode):
    version='M192-Codex-gpt-6.2-sol-high-compact'
