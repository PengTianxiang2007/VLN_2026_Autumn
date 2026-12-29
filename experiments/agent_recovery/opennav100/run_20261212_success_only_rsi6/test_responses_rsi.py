"""Exercise the real v2 memory, skill, handoff and update callbacks without network or GPU."""
from copy import deepcopy
from functools import partial
import json
import os
from unittest import TestCase
from unittest.mock import Mock, patch

from PIL import Image
import success_run as run
import test_recovery_memory as recovery
import test_success_only as feedback
from core.rsi_harness import run_responses


class ResponsesTest(TestCase):
    def backend(self, calls):
        requests = []

        def post(url, *, json, **kwargs):
            requests.append(deepcopy(json))
            i = len(requests)
            response = Mock(status_code=200)
            if i == len(calls) + 1:
                response.json.return_value = dict(model=json["model"], status="completed",
                    output=[dict(type="message", content=[dict(type="output_text", text="Done.")])])
                return response
            name, arguments = calls[i-1]
            response.json.return_value = dict(model=json["model"], status="completed",
                output=[dict(type="function_call", call_id=str(i), name=name, arguments=arguments)])
            return response

        for p in [patch.dict(os.environ, RECOVERY_API_KEY="offline"),
                  patch("requests.Session.post", side_effect=post)]:
            p.start()
            self.addCleanup(p.stop)
        return requests, partial(run_responses, endpoint="https://example.invalid/v1/responses")

    def test_skill_and_handoff(self):
        fixture = recovery.RecoveryTest()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        robot = recovery.Robot()
        rgb = fixture.root / "test.png"
        Image.new("RGB", (4, 4)).save(rgb)
        robot.image = lambda frame: rgb
        requests, runner = self.backend([
            ("step", "{"),
            ("run_skill", json.dumps(dict(path=fixture.path, arguments_json='{"matched":true}'))),
            ("handoff", '{"instruction":"Stop near the chair."}'),
        ])
        control = partial(run.control, runner=runner, model="gpt-6.1-terra", effort="high", service_tier="default")
        with patch.object(run.queue, "control", control):
            result = run.queue.next_intervention(robot, fixture.root, fixture.work, 1, "Find the chair.")
        self.assertEqual(result, ("navigation", 1, "Stop near the chair."))
        self.assertEqual(robot.frame, 7)
        self.assertEqual(requests[0]["service_tier"], "default")
        self.assertIn("Reached the arch.", requests[0]["input"][0]["content"][0]["text"])
        self.assertIn("run_skill", {t["name"] for t in requests[0]["tools"]})
        self.assertEqual(requests[1]["input"][-1]["call_id"], "1")
        output = requests[2]["input"][-1]
        self.assertEqual(output["call_id"], "2")
        self.assertEqual(output["output"][-1]["type"], "input_image")
        folder = fixture.root / "intervention_01"
        self.assertEqual(run.read(folder / "handoff_memory.json")["actions"], "FF")
        self.assertEqual(run.read(folder / "completed.json")["calls"], 3)
        self.assertEqual(run.read(folder / "memory_usage.json")["skills"][0]["result"], "executed")

    def test_improver(self):
        fixture = feedback.SuccessOnlyTest()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        run.rounds.initial_bank()
        requests, runner = self.backend([
            ("record_case", '{"case":"episode-1","observed":"Turned left.","proposal":"Check the chair."}'),
            ("publish_bank", '{"summary":"Recorded turn."}'),
        ])
        with patch.object(run.rounds, "COHORT", 1):
            run.summarize(1, [fixture.case], runner=runner)
        self.assertNotIn("PRIVATE", str(requests))
        self.assertEqual(requests[0]["model"], run.terra.WRITER)
        self.assertIn("Turned left.", (run.rounds.version(1) / "files/cases/episode-1.md").read_text())
        run.check_bank(1)
