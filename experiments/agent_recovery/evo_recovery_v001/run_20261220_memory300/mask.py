"""Remove one structured memory layer from the recovery agent's public interface."""
from copy import deepcopy


def project(memory, layer):
    m = deepcopy(memory)
    if layer == 'temporal':
        m.pop('temporal')
        m.pop('handoffs', None)
        m.pop('unreviewed', None)
        m['progress'].pop('observation', None)
    elif layer == 'spatial':
        m.pop('spatial')
    elif layer == 'progress':
        m.pop('progress')
    else:
        raise ValueError(layer)
    for row in m.get('temporal', []):
        row.pop('requests', None)
        if layer == 'spatial':
            row.pop('forks', None)
            row['errors'] = [e for e in row.get('errors', []) if 'fork' not in e and 'choice' not in e]
        if layer == 'progress':
            row.pop('proof', None)
            row['errors'] = [e for e in row.get('errors', []) if 'proof' not in e]
    return m


def install(base, layer):
    class MaskedAlarm(base.Alarm):
        def state(self):
            state = super().state()
            visible = project(self.ep.monitor.memory, layer)
            if layer == 'temporal':
                for key in ('last_checks', 'recent', 'prior_recoveries'):
                    state.pop(key)
            else:
                state['last_checks'] = visible['temporal'][-2:]
            if layer == 'progress':
                for key in ('goals', 'proof', 'arrival'):
                    state.pop(key)
            return state

        def dispatch(self, name, args):
            if self.final is None and name == 'observe' and not args['frames']:
                m = project(self.ep.monitor.memory, layer)
                m.setdefault('progress', {'proof': []})
                m.setdefault('spatial', [])
                m.setdefault('temporal', [{'start': self.t.frame, 'fact': ''}])
                ids = base.evidence_views(m, self.t.frame, self.moves)
                return self.state(), self.images(ids)
            result, images = super().dispatch(name, args)
            if name == 'memory' and 'memory' in result:
                result['memory'] = project(result['memory'], layer)
                if layer == 'temporal':
                    result.pop('executed', None)
            return result, images

    base.Alarm = MaskedAlarm
