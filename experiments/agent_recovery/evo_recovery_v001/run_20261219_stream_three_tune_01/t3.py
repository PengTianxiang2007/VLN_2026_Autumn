"""Only change how the expert is handed a final, already identifiable stopping location."""
from pathlib import Path
from importlib.util import module_from_spec,spec_from_file_location

def adapt(v):
    spec=spec_from_file_location('parent_preview',Path(__file__).with_name('t2.py'))
    parent=module_from_spec(spec)
    spec.loader.exec_module(parent)
    parent.adapt(v)
    cue='Omit explanations and extra conditions. Compare actual candidate actions with visible evidence.'
    assert v.base.PROMPT.count(cue)==1
    v.base.PROMPT=v.base.PROMPT.replace(cue,cue+"""
When only an identifiable stopping place remains, make the rewrite a single instruction
to stop at that place. Omit extra travel cues and landmarks beyond it. Judge the preview
against where to stop as well as direction. If already close, prefer a preview that stops
there over one likely to carry on past it.""")
    v.SolEpisode.version='M192-Codex-gpt-6.2-sol-high-three-options-final-place'
