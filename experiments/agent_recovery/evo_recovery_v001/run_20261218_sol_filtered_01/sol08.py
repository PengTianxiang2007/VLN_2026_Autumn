"""V2 text ablation. Rejoin the remaining original phrasing after a short correction."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

parent = Path(__file__).with_name('sol02.py')
spec = spec_from_file_location('original_suffix_parent', parent)
v2 = module_from_spec(spec)
spec.loader.exec_module(v2)
base, MODEL, EFFORT = v2.base, v2.MODEL, v2.EFFORT

start = base.PROMPT.index('For an edited command')
end = base.PROMPT.index('Compare actual candidate actions', start)
base.PROMPT = (base.PROMPT[:start] +
    '''For an edited command, give at most one short corrective clause, then copy
the remaining original clauses verbatim, including where to stop. Change a reference
only if it would be wrong from this view. Keep earlier words if needed to identify
the intended object or passage. Omit explanations and extra conditions. ''' +
    base.PROMPT[end:])


class SolEpisode(base.SolEpisode):
    version = 'M192-Codex-gpt-6.2-sol-high-original-suffix'
