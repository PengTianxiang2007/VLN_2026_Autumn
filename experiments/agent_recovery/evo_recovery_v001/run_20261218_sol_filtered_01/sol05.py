"""Sol02 with one handback criterion for ambiguous exits."""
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

anchor = 'After moving, probe again and hand back early.'
assert base.PROMPT.count(anchor) == 1
base.PROMPT = base.PROMPT.replace(anchor, '''After moving, probe again. At a choice of exits, hand back as soon as the
intended passage is distinguishable from the rejected one in the current view.
A preview consisting only of turns cannot establish which doorway will be taken.
If the choice is still ambiguous, use the smallest correction that makes it clear,
leaving the crossing to StreamVLN.''')

class SolEpisode(base.SolEpisode):
    version = 'M192-Codex-gpt-6.2-sol-high-compact-clear-exit'
