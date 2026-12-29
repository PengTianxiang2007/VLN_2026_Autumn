"""Run the real queue, memory tools and JS planner using a small in-process robot."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import success_run as run
import recovery_memory
from memory_bank import Editor, catalog, hints, status
from success_evidence import Review, usage_view


class Robot:
    frame = 5
    remaining = 300
    finished = False
    checkpoints = {"case": "episode-1", "alarm": {"A": 1, "B": 4}}

    def status(self):
        return dict(frame_id=self.frame, remaining=self.remaining)

    def step(self, action):
        self.frame += 1
        self.remaining -= 1

    def image(self, frame):
        return Path(f"rgb-{frame}.png")


class RecoveryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.work = self.root / "workspace"
        (self.work / "notes").mkdir(parents=True)
        (self.work / "notes/shared.md").write_text("Check openings.")
        self.review = Review(dict(case="episode-1", success=1), {}, {})
        self.reviews = {"episode-1": self.review}
        self.editor = Editor(self.work, 1, self.reviews)
        self.editor.dispatch("record_case", dict(case="episode-1", observed="Reached the arch.",
                                                proposal="Look left."))
        self.path = "skills/arch.js"
        self.skill = dict(path=self.path, cases=["episode-1"], purpose="Approach arch",
                          when="arch aligned in front", example_json='{"matched":true}',
                          content="""function plan(state,args) {
                            if (!args.matched) return [{tool:"observe",arguments:{}}];
                            return [{tool:"step",arguments:{action:"forward",count:2}}];
                          }""")
        self.editor.dispatch("write_skill", self.skill)

    def test_repeat_intervention_and_usage(self):
        robot = Robot()
        def first(folder, prompt, specs, call, done, **options):
            self.assertIn("Reached the arch.", prompt)
            self.assertIn("arch aligned in front", prompt)
            self.assertIn("arguments_json", prompt)
            self.assertNotIn("Earlier handoffs", prompt)
            self.assertEqual(options["model"], run.queue.MODEL)
            call("read_memory", dict(path=self.path))
            call("write_memory", dict(path="notes/private.md", content="PRIVATE"))
            _, images = call("run_skill", dict(path="skills/review.js", arguments_json="{}"))
            self.assertEqual([i for i, _ in images], [5, 1, 4])
            call("run_skill", dict(path=self.path, arguments_json="{}"))
            with self.assertRaises(ValueError):
                call("run_skill", dict(path=self.path, arguments_json="[]"))
            call("run_skill", dict(path=self.path, arguments_json=self.skill["example_json"]))
            call("step", dict(action="turn_left"))
            call("handoff", dict(instruction="Stop near the chair.", progress="Passed the arch.",
                                 check_next="Watch for an overshoot."))
            self.assertTrue(done())
            return 8

        with patch.object(recovery_memory, "run_codex", first):
            result = run.queue.next_intervention(robot, self.root, self.work, 1, "Enter and find the chair.")
        self.assertEqual(result, ("navigation", 1, "Stop near the chair."))
        first_dir = self.root / "intervention_01"
        self.assertEqual(run.read(first_dir / "handoff_memory.json")["actions"], "FFL")
        self.assertFalse(recovery_memory.prior_handoffs(self.root / "other" / "intervention_02"))
        usage_file = first_dir / "memory_usage.json"
        raw = run.read(usage_file)
        raw["skills"][-1].update(arguments="PRIVATE", xyz=[9.99], result_text="PRIVATE")
        raw["distance"] = 123.45
        run.save(usage_file, raw)
        usage = usage_view(usage_file, 5, 8)
        self.assertEqual(usage["reads"], [self.path])
        self.assertEqual(usage["writes"], ["notes/private.md"])
        self.assertEqual(usage["injected"], ["notes/shared.md", "cases/episode-1.md"])
        self.assertEqual([e["result"] for e in usage["skills"]],
                         ["executed", "observe_only", "failed", "executed"])
        self.assertEqual((usage["skills"][-1]["start"], usage["skills"][-1]["end"]), (5, 7))
        for token in ("PRIVATE", "9.99", "123.45"):
            self.assertNotIn(token, json.dumps(usage))
        raw["reads"].append("../score.json")
        run.save(usage_file, raw)
        with self.assertRaises(ValueError):
            usage_view(usage_file, 5, 8)

        robot.frame += 4
        run.save(self.root / "streamvln_01/alarm.json", Robot.checkpoints)
        def second(folder, prompt, specs, call, done, **options):
            for fragment in ("Passed the arch.", "Watch for an overshoot.", "Enter and find the chair.", "FFL"):
                self.assertIn(fragment, prompt)
            self.assertNotIn("PRIVATE", prompt)
            self.assertEqual(call("observe", {})[0]["frame_id"], 4)
            call("handoff", dict(instruction="Continue to the chair."))
            return 2
        with patch.object(recovery_memory, "run_codex", second):
            run.queue.next_intervention(robot, self.root, self.work, 2, result[2])
        record = run.read(self.root / "intervention_02/handoff_memory.json")
        self.assertEqual(record["moves"], 0)
        self.assertEqual(record["handed_back"], "Continue to the chair.")

    def test_status_and_scope(self):
        self.assertNotIn(self.path, hints(catalog(self.work), "episode-2"))
        event = dict(path=self.path, revision=1, result="observe_only")
        def update(n):
            self.review.documents["intervention_01/memory_usage.json"] = json.dumps({"skills": [event, event]})
            return Editor(self.work, n, self.reviews)
        self.assertEqual(status(update(2).registry[self.path]), "Proposed")
        event["result"] = "executed"
        editor = update(3)
        self.assertEqual(status(editor.registry[self.path]), "Observed")
        self.assertEqual(status(update(4).registry[self.path]), "Supported")
        self.review.brief["success"] = 0
        editor = update(5)
        self.assertEqual(editor.registry[self.path]["uses"]["episode-1"], {"3": 1, "4": 1, "5": 0})
        editor.dispatch("retire_skill", dict(path=self.path, reason="No longer applicable."))
        self.assertEqual(status(catalog(self.work)[self.path]), "Deprecated")
        self.assertNotIn(self.path, hints(catalog(self.work), "episode-1"))
        editor.dispatch("write_skill", dict(self.skill, content=self.skill["content"].replace("count:2","count:1")))
        self.assertEqual(status(catalog(self.work)[self.path]), "Proposed")

    def test_archive_and_bounds(self):
        self.review.brief["success"] = 0
        editor = Editor(self.work, 2, self.reviews)
        editor.dispatch("record_case", dict(case="episode-1", observed="Missed the chair.", proposal="Look right."))
        editor.dispatch("record_case", dict(case="episode-1", observed="Passed the chair.", proposal="Look right."))
        card = (self.work / "cases/episode-1.md").read_text()
        self.assertIn("success [Observed R1]", card)
        self.assertIn("failure [Observed R2]", card)
        self.assertIn("next [Proposed R2]", card)
        self.assertNotIn("Look left.", card)
        archived = editor.dispatch("read_memory", dict(path="cases/episode-1_r1.md"))[0]
        self.assertIn("Look left.", archived)
        self.assertNotIn("Missed the chair.", archived)
        with self.assertRaises(ValueError):
            editor.dispatch("record_case", dict(case="episode-1", observed="a"*421, proposal=""))
        for path in ("cases/episode-1.md", "skills/arch.js", "notes/shared.md"):
            with self.assertRaises(ValueError):
                editor.dispatch("write_memory", dict(path=path, content="x"*2201))


if __name__ == "__main__":
    unittest.main()
