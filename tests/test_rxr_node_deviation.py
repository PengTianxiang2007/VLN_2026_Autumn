import unittest

from core.rxr_node_deviation import Arrival, ArrivalDetector, ProgressTracker, uniform_eight


class NodeDeviationTest(unittest.TestCase):
    def test_strict_consecutive_arrivals_and_reentry(self):
        detector = ArrivalDetector()
        matches = [(0, "P01", .81), (1, "P01", .8), (2, "P01", .81),
                   (3, "P02", .9), (4, "P02", .81), (5, "P02", .95),
                   (6, "P01", .9), (8, "P01", .9), (9, "P01", .91)]
        arrivals = [detector.push(*m) for m in matches]
        self.assertEqual([a for a in arrivals if a], [Arrival("P02", 4), Arrival("P01", 9)])

    def test_eight_frames_and_only_accepted_progress(self):
        graph = {"nodes": {p: {"branches": {"B1": "door"}} for p in ["P01", "P02", "P03"]}}
        tracker = ProgressTracker("Go through the hall and turn left at the door.", graph)
        contexts = []
        answers = iter(["未偏航|Reached the hall.", "未偏航|B9|Bad branch.",
                        "未偏航|B1|Turned at the door.", "偏航"])

        def judge(context):
            contexts.append(context)
            return next(answers)

        tracker.review(Arrival("P01", 7), judge)
        self.assertEqual(contexts[0]["frames"], list(range(8)))
        with self.assertRaises(ValueError):
            tracker.review(Arrival("P02", 11), judge)
        self.assertEqual(tracker.anchor, Arrival("P01", 7))
        tracker.review(Arrival("P02", 11), judge)
        self.assertEqual(contexts[2]["progress_at_A"], "Reached the hall.")
        self.assertEqual(contexts[2]["frames"], [7, 8, 8, 9, 9, 10, 10, 11])
        self.assertEqual(tracker.review(Arrival("P03", 32), judge), "偏航")
        self.assertEqual(contexts[3]["progress_at_A"], "Turned at the door.")
        self.assertEqual(uniform_eight(11, 32), list(range(11, 33, 3)))
        self.assertEqual(tracker.anchor, Arrival("P02", 11))
        with self.assertRaises(ValueError):
            tracker.review(Arrival("P01", 40), judge)
