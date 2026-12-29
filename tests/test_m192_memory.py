"""Compare the unified M192 bank with the original split detector state."""
import json
import unittest

from core.evo_recovery import m192_memory, route_review_interval as interval, structured
from core.evo_recovery.m192_control import evidence_views


class MemoryLayout(unittest.TestCase):
    def test_roundtrip_and_detector_inputs(self):
        text = 'Take the left hall. Stop.'
        old = structured.new_memory(text)
        new = m192_memory.new_memory(text)
        self.assertIsNone(m192_memory.latest_fork(new))
        pending = dict(at=10, exits=['left hall', 'right door'], choice=0, via=0)
        resolved = dict(pending, choice=1, via=13)
        actions = [1] * 40
        for start, changes in [(0, [pending]), (10, [resolved]), (20, [])]:
            end = start + 10
            def request(bank):
                if start == 0:
                    return structured.review_input(bank, actions, start, end, False)
                return interval.review_input(bank, actions, start, end)
            frames, data = request(old)
            self.assertEqual(request(new), (frames, data))
            answer = dict(cuts=[4, 5], proof=[10], evidence=end, fact=str(end),
                          verdict='off', forks=changes)
            for bank in (old, new):
                structured.update(bank, frames, dict(data, proposed_stop=False), answer, actions[:end])
            saved = json.loads(json.dumps(new))
            self.assertEqual(set(saved), {'spatiotemporal', 'progress'})
            self.assertEqual(m192_memory.history(saved), m192_memory.history(old))
            self.assertEqual(m192_memory.junctions(saved), m192_memory.junctions(old))
            self.assertEqual(saved['progress'], old['progress'])
            self.assertEqual(evidence_views(saved, end, []), evidence_views(old, end, []))
            new = m192_memory.M192Memory(saved)
        self.assertEqual(new['spatiotemporal'][0]['forks'], [pending])
        self.assertEqual(new['spatiotemporal'][1]['forks'], [resolved])
        self.assertEqual(new['spatiotemporal'][2]['forks'], [])
        self.assertEqual(interval.review_input(new, actions, 30, 40)[1]['prior'],
                         dict(last_fact='30', latest_fork=resolved, proof=[10]))

    def test_correction_preserves_first_insertion_order(self):
        first = dict(at=3, choice=0)
        second = dict(at=7, choice=1)
        revised = dict(first, choice=2)
        bank = dict(spatiotemporal=[dict(forks=[first, second]), dict(forks=[revised])])
        self.assertEqual(m192_memory.junctions(bank), [revised, second])
        self.assertEqual(m192_memory.latest_fork(bank), second)
