"""Count forward attempts since new, explicitly supported clause progress."""
from bind import PREVIOUS, load

common = load(PREVIOUS, 'observations')
pending, augment = common.pending, common.augment


class Progress:
    def __init__(self, instruction):
        self.words = instruction.casefold().split()
        self.seen = 0
        self.moves = 0

    def advance(self, x, w, actions):
        self.moves += actions.count(1)
        segment = w.get('segment', {})
        if segment.get('valid'):
            prefix = segment['prefix'].casefold().split()
            if len(prefix) > self.seen and self.words[:len(prefix)] == prefix:
                self.seen = len(prefix)
                self.moves = 0
        x['since_progress'] = self.moves
        return x


def observe(history, case, extra):
    progress = Progress(case['instruction'])
    for w, x in zip(history, common.observe(history, case, extra)):
        yield progress.advance(x, w, case['actions'][w['start']:w['end']])
