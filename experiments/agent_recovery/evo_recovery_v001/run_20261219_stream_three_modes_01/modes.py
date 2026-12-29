"""Frozen V2 with three outcomes. A branch re-entry is a preference, never a scripted path."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re

source=Path(__file__).resolve().parent.parent/'run_20261218_sol_filtered_01/sol02.py'
spec=spec_from_file_location('v2_three_options',source)
v2=module_from_spec(spec)
spec.loader.exec_module(v2)
base,MODEL,EFFORT=v2.base,v2.MODEL,v2.EFFORT

old='For a concrete conflict you can probe a same-command restart or an edited remaining English'
assert base.PROMPT.count(old)==1
base.PROMPT=base.PROMPT.replace(old,'''There are three outcomes: A continues the original queue, C restarts here with a
rewritten remaining instruction, and EC physically corrects then restarts with a rewrite.
A probe previews a rewrite without moving or changing the expert. It is not a takeover.
Prefer the least intervention supported by the evidence. If the pose is already useful and
the issue is how to interpret the remaining route, try a rewrite here.
For a concrete conflict you may probe a rewritten remaining English''')
cue='a recognizable junction or orientation. F attempts 0.25 m, L/R rotate 15 degrees.'
assert base.PROMPT.count(cue)==1
base.PROMPT=base.PROMPT.replace(cue,'''a recognizable junction or orientation. When a wrong branch is the issue, prefer to
consult this route's memory and earlier views to identify the mistaken choice. If useful,
physically retrace to that junction, enter the correct branch and verify the new view
before handing back. Prefer evidence of being on the intended path over merely facing
its entrance. This is a preference, not a mandatory detour. Use current evidence and
judgment if the branch is uncertain, the route is already regained, or a smaller correction
suffices. Avoid taking over the expert's remaining route. F attempts 0.25 m, L/R rotate 15 degrees.''')
for tool in base.TOOLS:
    if tool['name']=='probe':
        tool['description']=('Preview a fresh StreamVLN session on this frame with a rewritten, complete '
            'remaining instruction. It must differ from the current instruction. Retain up to two '
            'candidates here. No motion.')
    elif tool['name']=='handoff':
        tool['description']=('Finalize once. Choose A for the original queue unchanged before moving, or '
            'the ID of a rewrite probed at the current frame. After any motion a current rewrite is required. '
            'Cite a viewed frame, next original requirement and brief observable reason.')


def words(s):
    return re.findall(r'\w+',s.casefold())


class ThreeOptions(base.Alarm):
    def probe(self,instruction):
        command=base.text(instruction)
        if not words(command) or words(command)==words(self.plan['instruction']):
            raise ValueError('Rewrite the remaining instruction. Do not restart the same command.')
        return super().probe(command)


base.Alarm=ThreeOptions


class SolEpisode(base.SolEpisode):
    version='M192-Codex-gpt-6.2-sol-high-three-options'
