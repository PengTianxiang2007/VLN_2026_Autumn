"""Candidate family and planned controls. No outcome-dependent fallback."""
from decisions import Rule,replace

PANEL={
    'M6':Rule(),
    'M7':Rule('graph'),
    'M8':Rule('graph',move='corroborated',persistence='checked',endpoint='agreement'),
    'M9':Rule('graph',frontier=True),
    'M10':Rule('graph',move='delayed',persistence='strong',endpoint='agreement'),
    'M11':Rule(frontier=True),
}
PRIMARY='M9'
CONTROLS={
    'M9_even':replace(PANEL['M9'],arm='even'),
    'M9_no_sequence':replace(PANEL['M9'],continuity=False),
    'recalibrated':Rule(continuity=False,spatial_guard=False),
}
ALL={**PANEL,**CONTROLS}
