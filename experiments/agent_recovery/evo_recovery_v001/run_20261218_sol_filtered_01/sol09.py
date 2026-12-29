"""V2 with an active handoff at the last route requirement. Same tools, expert and budget."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

spec = spec_from_file_location('terminal_parent', Path(__file__).with_name('sol02.py'))
v2 = module_from_spec(spec)
spec.loader.exec_module(v2)
base, MODEL, EFFORT = v2.base, v2.MODEL, v2.EFFORT

cue = 'Use handoff once, then end the turn immediately.'
assert base.PROMPT.count(cue) == 1
base.PROMPT = base.PROMPT.replace(cue, '''For the final approach, aim to hand back where the expert can stop correctly.
Check that this is the intended instance by tracing the ordered approach in actual views.
Proximity to a lookalike alone does not justify accepting a stop. If identity is unclear,
look back at the last reliable choice and use a short real turn if it can resolve the ambiguity.
If already at the right spot with a pending STOP, allow it. If only the final approach remains,
the spot is clear, and the expert would stop short or pass it, use small physical moves
toward the correct stopping side, inspecting each batch. Shorten batches as you approach.
At the spot, probe a brief instruction to stop here at the observed target and prefer
an immediate STOP proposal supported by the view. Leave STOP to the expert and its monitor.
If unsure or too far, restore the route for the expert instead of forcing a stop.
''' + cue)


class SolEpisode(base.SolEpisode):
    version = 'M192-Codex-gpt-6.2-sol-high-terminal-approach'
