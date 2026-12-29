"""T2 changes only the choice between a supported rewrite and moving on its behalf."""
def adapt(v):
    cue="the issue is how to interpret the remaining route, try a rewrite here."
    assert v.base.PROMPT.count(cue)==1
    v.base.PROMPT=v.base.PROMPT.replace(cue,cue+"""
When choosing between C and EC, compare the rewrite preview with the first corrective
action you would take yourself. If it already starts a correction supported by the views,
prefer C and let the expert do it. A turn can start realignment without proving entry.
Use EC when that start is inadequate, contradicted, or has already failed here.""")
    v.SolEpisode.version='M192-Codex-gpt-6.2-sol-high-three-options-preview'
