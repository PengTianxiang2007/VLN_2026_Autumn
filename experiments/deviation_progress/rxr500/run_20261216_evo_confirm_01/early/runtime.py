"""Add the same limited progress state on a live stream as on the offline prefix."""
from bind import PREVIOUS, load
from observations import Progress

parent = load(PREVIOUS, 'runtime')
combined, decide = parent.combined, parent.decide


class Monitor(parent.Monitor):
    def __init__(self, instruction, *args, **kwargs):
        super().__init__(instruction, *args, **kwargs)
        self.progress_guard = Progress(instruction)

    def advance(self, w, actions, repetition=None):
        x = super().advance(w, actions, repetition)
        return self.progress_guard.advance(x, w, actions)


def evidence_at(x):
    return dict(parent.evidence_at(x), forward_attempts_since_progress=x['since_progress'])
