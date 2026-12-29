"""CPU-only tests of the evidence boundary and one synthetic bank update."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import success_run as run
from success_evidence import build_review, POLICY


class SuccessOnlyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = self.root = Path(tmp.name)
        for module in (run, run.rounds, run.full, run.queue):
            change = patch.object(module, "OUT", root)
            change.start()
            self.addCleanup(change.stop)
        self.case = dict(case="episode-1", instruction="Go left at the chair.", episode_id="1",
                         baseline=dict(success=0, spl=0))
        directory = root / "round_1/episode-1"
        self.attempt = attempt = directory / "attempt_001"
        capture = attempt / "capture/scene/1/attempt_test"
        private = dict(xyz=[0, 0, 0], yaw_deg=123.456, quaternion_xyzw=[1, 0, 0, 0],
                       reference_locations=["PRIVATE"], goals=["PRIVATE"], metadata="PRIVATE")
        self.score = dict(case="episode-1", episode_id="1", seed=100, original=self.case["baseline"],
                          attempt="attempt_001", success=1, distance=4.321, spl=0.4321,
                          moves=1, total_agent_moves=1, interventions=[
                              dict(start_global_frame=1, global_frame=2, moves=1,
                                   next_instruction="Walk to the chair.", extra=private)])
        run.save(directory / "score.json", self.score)
        run.save(attempt / "first_leg.json", dict(capture=str(capture), **private))
        run.save(attempt / "placement.json", private)
        run.save(capture / "episode.json", private)
        run.save(attempt / "intervention_01/checkpoints.json", dict(
            alarm=dict(A=0, B=1, available_at=1, **private),
            checkpoints=[dict(frame=1, available_at=1, review_verdict="OFF_ROUTE", **private)]))
        (capture / "trace.jsonl").write_text("".join(
            json.dumps(dict(step=i, action=a, pose=private, camera=private, rgb="../hidden.png")) + "\n"
            for i, a in enumerate([None, "MOVE_FORWARD"])))
        (attempt / "actions.jsonl").write_text(json.dumps(
            dict(frame_id=2, action="turn_left", before=private, after=private, camera=private)))
        (attempt / "intervention_01/context.jsonl").write_text("PRIVATE")
        (attempt / "workspace/notes").mkdir(parents=True)
        (attempt / "workspace/notes/shared.md").write_text("PRIVATE")

    def test_only_success_changes_the_feedback(self):
        original = build_review(self.case, self.score, self.attempt)
        different = dict(self.score, spl=0.5, distance=0.1, original={"success": 1}, heading="PRIVATE")
        self.assertEqual(original, build_review(self.case, different, self.attempt))
        different.update(success=0)
        self.assertNotEqual(original, build_review(self.case, different, self.attempt))
        with self.assertRaises(ValueError):
            build_review(self.case, dict(different, success=0.3), self.attempt)

    def test_update_through_actual_tool_boundary(self):
        run.rounds.initial_bank()
        usage = dict(injected=["notes/shared.md"], suggested=[], reads=["notes/shared.md"],
                     writes=[], skills=[], extra=dict(xyz="PRIVATE", distance=4.321))
        run.save(self.attempt / "intervention_01/memory_usage.json", usage)

        def fake_agent(folder, prompt, tools, dispatch, done, **kwargs):
            case = {"case": "episode-1"}
            self.assertIn('"success": 1', prompt)
            documents = dispatch("list_evidence", case)[0]
            self.assertEqual(documents, ["intervention_01/checkpoints.json", "intervention_01/memory_usage.json",
                                         "trajectory.jsonl"])
            visible = [prompt]
            for artifact in documents:
                page = dispatch("read_evidence", dict(case, artifact=artifact))[0]
                visible.append(page["content"])
                part = dispatch("read_evidence", dict(case, artifact=artifact, offset=1))[0]
                self.assertEqual(part["content"], page["content"][1:])
            self.assertEqual(json.loads(visible[2])["reads"], ["notes/shared.md"])
            self.assertIn("turn_left", visible[-1])
            for key in ("PRIVATE", "4.321", "0.4321", "123.456", "xyz", "quaternion", "distance", '"spl"'):
                self.assertNotIn(key, "".join(visible))
            for forbidden in ("actions.jsonl", "placement.json", "episode.json", "trace.jsonl", "score.json",
                              "intervention_01/context.jsonl", "intervention_01/handoff_memory.json",
                              "intervention_01/skill_calls.jsonl", "worker/notes/shared.md", "../score.json"):
                with self.assertRaises(ValueError):
                    dispatch("read_evidence", dict(case, artifact=forbidden))
            for frame, filename in [(0, "0000.png"), (1, "00001.png"), (2, "00002.png")]:
                result, images = dispatch("see_frame", dict(case, frame=frame))
                self.assertEqual((result, images[0][1].name), ({"frame": frame}, filename))
            with self.assertRaises(ValueError):
                dispatch("see_frame", dict(case, frame=3))
            with self.assertRaises(ValueError):
                dispatch("read_memory", {"path": "../score.json"})
            self.assertEqual(dispatch("list_memory", {})[0], ["notes/shared.md", "skills/review.js"])
            dispatch("record_case", {**case, "observed": "Turned left.", "proposal": "Check the chair."})
            dispatch("publish_bank", {"summary": "Recorded observed turn."})
            self.assertTrue(done())

        with patch.object(run.rounds, "COHORT", 1), patch.object(run, "run_codex", fake_agent):
            run.summarize(1, [self.case])
        bank = run.rounds.version(1)
        self.assertEqual(run.check_bank(1), run.bank_hash(bank / "files"))
        self.assertEqual(run.read(bank / "revision.json")["policy"], POLICY)
        self.assertNotIn("spl", (bank / "evidence.json").read_text())
        self.assertEqual(run.read(self.attempt.parent / "score.json"), self.score)
        meta = run.read(bank / "revision.json")
        del meta["policy"]
        run.save(bank / "revision.json", meta)
        with self.assertRaises(ValueError):
            run.check_bank(1)

    def test_no_import_of_old_memory(self):
        with self.assertRaises(ValueError):
            run.prepare_run()
        run.rounds.initial_bank()
        bank = run.rounds.version(0)
        (bank / "files/notes/shared.md").write_text("PRIVATE")
        run.save(bank / "revision.json", dict(version=0, sha256=run.bank_hash(bank / "files")))
        with self.assertRaises(ValueError):
            run.check_bank(0)


if __name__ == "__main__":
    unittest.main()
