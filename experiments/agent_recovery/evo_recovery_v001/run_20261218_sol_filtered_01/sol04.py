"""Ablate candidate previews. A restart generates its first plan only after selection."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

source = Path(__file__).resolve().parent.parent/'run_20261218_m192_sol_high_01/run.py'
spec = spec_from_file_location('direct_handoff', source)
base = module_from_spec(spec)
spec.loader.exec_module(base)
MODEL, EFFORT = base.MODEL, base.EFFORT

# Same handoff wording as sol02.
cue='Compare actual candidate actions with visible evidence.'
assert base.PROMPT.count(cue)==1
base.PROMPT=base.PROMPT.replace(cue,'''For an edited command, give StreamVLN one short corrective clause, then the remaining
original route. Make the last clause state exactly where to stop, distinguishing that spot
from nearby landmarks. Omit explanations and extra conditions. '''+cue)

base.TOOLS = [tool for tool in base.TOOLS if tool['name'] != 'probe']
handoff = next(tool for tool in base.TOOLS if tool['name'] == 'handoff')
handoff['description'] = (
    'Finalize once. A keeps the original queue unchanged, only before moving. '
    'B restarts the current instruction. C restarts with your complete remaining instruction. '
    'Supply instruction only for C, otherwise an empty string. '
    'Cite a viewed frame, next original requirement and brief observable reason.')
schema = handoff['inputSchema']
schema['properties']['choice'] = dict(type='string', enum=['A', 'B', 'C'])
schema['properties']['instruction'] = base.STR
schema['required'].append('instruction')
base.PROMPT = (base.PROMPT
    .replace(' Do not interrupt just because a probe differs.', '')
    .replace('you can probe a same-command restart or an edited remaining English',
             'you can choose a same-command restart B or an edited remaining English')
    .replace('instruction. Anchor it', 'instruction C. Anchor it')
    .replace(' Compare actual candidate actions with visible evidence.', '')
    .replace('After moving, probe again and hand back early.', 'After moving, hand back early.'))


class Direct(base.Alarm):
    def dispatch(self, name, a):
        if name == 'probe':
            raise ValueError('No previews')
        if name == 'handoff' and self.final is None and a['choice'] in ('B', 'C'):
            if a['frame'] != self.t.frame or self.t.frame not in self.seen or a['evidence'] not in self.seen:
                raise ValueError('Observe this frame and cite a viewed frame')
            base.text(a['target'])
            base.text(a['reason'])
            command = self.plan['instruction'] if a['choice'] == 'B' else base.text(a['instruction'])
            self.takeover()
            with self.ep.expert.isolate():
                session = self.ep.expert.open(command, [], self.t)
                try:
                    plan = self.ep._predict(session, 'native')
                except BaseException:
                    session.close()
                    raise
            self.pool[a['choice']] = (session, plan)
        return super().dispatch(name, a)


base.Alarm = Direct


class SolEpisode(base.SolEpisode):
    version = 'M192-Codex-gpt-6.2-sol-high-compact-no-preview'
