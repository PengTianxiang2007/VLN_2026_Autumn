"""Exercise T2's actual alarm and Responses serialization without network, GPU or model calls."""
import json
import os
import tempfile
import unittest
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

from PIL import Image
import run as t2
from codex_agent import model_image

ENDPOINT = "https://example.invalid/v1/responses"
MODEL = "gpt-6.1-terra"
EFFORT = "xhigh"
PROBE = ("probe", {"instruction": "Stop beside the sofa."})
MOVE = ("move", {"frame": 8, "actions": "LF", "expect": "sofa ahead"})


def handoff(choice, frame=8):
    return "handoff", dict(frame=frame, choice=choice, evidence=frame, target="stop", reason="sofa")


class ContractTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=t2.ROOT / "outputs")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.log = self.root / "alarm-01/try-0"
        env = patch.dict(os.environ, RECOVERY_API_KEY="offline-key", RECOVERY_RESPONSES_ENDPOINT=ENDPOINT)
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(t2.configure, "codex", t2.BASE["model"], t2.BASE["effort"])
        self.v = t2.configure("responses", MODEL, EFFORT)
        self.old = NS(close=Mock(), fingerprint=lambda: "unchanged")
        self.moves, self.requests = [], []
        self.plan = dict(instruction="Turn left and stop near the sofa.", actions=["left"], proposal_id="N0")

        def image(frame):
            path = self.root / f"{frame}.png"
            Image.new("RGB", (8, 6), (frame * 18, 23, 41)).save(path)
            return path

        trace = NS(root=self.root, frame=8, left=40, start=perf_counter(), rows=[], event=Mock(), image=image)
        memory = dict(temporal=[dict(start=0, fact="")], spatial=[],
                      progress=dict(instruction=self.plan["instruction"], goals=[], proof=[]))

        def commit(actor, action, proposal_id):
            self.assertEqual(actor, "external")
            self.moves.append(action)
            trace.frame += 1
            trace.left -= 1
            trace.rows.append(dict(frame=trace.frame, actor=actor, executed=action))

        def predict(session, label):
            self.ep.probes += 1
            return dict(instruction=session.command, actions=["forward"])

        def fresh(command, history, current):
            self.assertEqual(history, [])
            self.assertIs(current, trace)
            return NS(command=command, close=Mock())

        self.ep = NS(trace=trace, session=self.old, version=self.v.SolEpisode.version, decisions=[],
                     takeovers=0, probes=0, _prefix=Mock(return_value="prefix"), _boundary=Mock(),
                     _commit=commit, _predict=predict, cfg=NS(max_moves=24),
                     expert=NS(open=fresh, isolate=nullcontext), monitor=NS(moved=Mock(), memory=memory))

    def exercise(self, script):
        steps = iter(script)

        def post(url, **kw):
            self.assertEqual(url, ENDPOINT)
            body = deepcopy(kw["json"])
            self.requests.append(body)
            self.assertEqual(body["model"], MODEL)
            self.assertEqual(body["reasoning"]["effort"], EFFORT)
            self.assertFalse(body["parallel_tool_calls"])
            self.assertEqual(body["input"][0]["content"][0]["text"], t2.CONTRACT["prompt"])
            self.assertEqual([(f["name"], f["parameters"], f["description"]) for f in body["tools"]],
                             [(f["name"], f["inputSchema"], f["description"]) for f in t2.CONTRACT["tools"]])
            step = next(steps)
            if step == "retry":
                return Mock(status_code=503, headers={})
            name, args, *custom = step
            cid = custom[0] if custom else str(len(self.requests))
            item = dict(type="function_call", call_id=cid, name=name, arguments=json.dumps(args))
            reply = Mock(status_code=200)
            reply.json.return_value = dict(status="completed", model=MODEL, reasoning={"effort": EFFORT},
                                           output=[item], usage={"input_tokens": 10, "output_tokens": 5})
            return reply

        with patch("requests.Session.post", side_effect=post), patch("time.sleep"), \
             patch("subprocess.Popen", side_effect=AssertionError("Unexpected CLI launch")):
            answer = self.v.SolEpisode._decide(self.ep, self.plan, [], dict(observed_at=8, decided_at=8))
        self.assertEqual(len(self.requests), len(script))
        self.assertEqual((self.log/"prompt.txt").read_text(), t2.CONTRACT["prompt"])
        for p in self.log.iterdir():
            self.assertNotIn("offline-key", p.read_text())
        self.events = list(map(json.loads, (self.log/"context.jsonl").read_text().splitlines()))
        self.assertEqual(self.events[-1]["tool"], "handoff")
        return answer

    def test_continue_and_multimodal_memory(self):
        answer = self.exercise([("observe", {"frames": []}), ("memory", {}), PROBE, handoff("A")])
        self.assertIs(answer, self.plan)
        self.assertIs(self.ep.session, self.old)
        self.assertEqual(self.ep.takeovers, 0)
        self.old.close.assert_not_called()
        output = self.requests[1]["input"][-1]
        self.assertEqual(output["call_id"], "1")
        self.assertEqual(output["output"][-2]["text"], "frame 8")
        self.assertEqual(output["output"][-1]["image_url"],
                         model_image(self.root/"8.png")["imageUrl"])
        self.assertEqual(self.requests[2]["input"][2], output)
        self.assertIn("memory", self.events[1]["result"])

    def test_rewrite(self):
        answer = self.exercise([("observe", {"frames": [8]}),
                                ("probe", {"instruction": self.plan["instruction"]}), PROBE, handoff("P1")])
        self.assertIn("error", self.events[1])
        self.assertEqual(self.ep.decisions[0]["option"], "C")
        self.assertEqual(answer["instruction"], PROBE[1]["instruction"])
        self.assertEqual(self.moves, [])
        self.old.close.assert_called_once()

    def test_move_retry_and_new_probe(self):
        self.exercise([("observe", {"frames": [8]}), PROBE, MOVE, "retry", handoff("A", 10),
                       handoff("P1", 10), PROBE, handoff("P2", 10)])
        self.assertEqual(self.moves, ["left", "forward"])
        self.assertEqual(self.requests[3], self.requests[4])
        self.assertEqual(self.events[2]["images"], ["frame 9", "frame 10"])
        self.assertTrue(all("error" in e for e in self.events[3:5]))
        d = self.ep.decisions[0]
        self.assertEqual((d["option"], d["handoff_option"], d["handoff_at"]), ("E", "C", 10))
        self.assertEqual(self.ep.probes, 2)

    def test_duplicate_call_cannot_replay_move(self):
        with self.assertRaisesRegex(RuntimeError, "repeated tool call"):
            self.exercise([("observe", {"frames": [8]}), MOVE, ("move", dict(MOVE[1], frame=10), "2")])
        self.assertEqual(self.moves, ["left", "forward"])

    def test_deepseek_native_tool_history(self):
        self.v = t2.configure("deepseek", "deepseek-flash", "max", api_key="offline-key")
        steps = iter([("observe", {"frames": [8]}), ("memory", {}), MOVE, PROBE, handoff("P1", 10)])

        def post(url, **kw):
            self.assertEqual(url, "https://api.deepseek.com/chat/completions")
            body = deepcopy(kw["json"])
            self.requests.append(body)
            self.assertEqual(body["reasoning_effort"], "max")
            self.assertEqual(body["thinking"]["type"], "enabled")
            self.assertEqual(body["messages"][1]["content"], t2.CONTRACT["prompt"])
            self.assertEqual([s["function"]["name"] for s in body["tools"]],
                             [s["name"] for s in t2.CONTRACT["tools"]])
            name, args = next(steps)
            cid = str(len(self.requests))
            call = dict(id=cid, type="function", function=dict(name=name, arguments=json.dumps(args)))
            msg = dict(content=None, reasoning_content="private-fixture", tool_calls=[call])
            reply = Mock(status_code=200)
            reply.json.return_value = dict(model="deepseek-flash",
                                           choices=[dict(finish_reason="tool_calls", message=msg)])
            return reply

        with patch("requests.Session.post", side_effect=post), patch("subprocess.Popen", side_effect=AssertionError):
            self.v.SolEpisode._decide(self.ep, self.plan, [], dict(observed_at=8, decided_at=8))
        self.assertEqual(len(self.requests), 5)
        self.assertEqual(self.moves, ["left", "forward"])
        messages = self.requests[-1]["messages"]
        for n in range(4):
            assistant, result = messages[2+2*n:4+2*n]
            self.assertEqual(assistant["reasoning_content"], "private-fixture")
            self.assertEqual(result["tool_call_id"], assistant["tool_calls"][0]["id"])
        self.assertEqual(messages[7]["content"][-1]["type"], "image_url")
        for f in self.log.iterdir():
            self.assertNotIn("private-fixture", f.read_text())
            self.assertNotIn("offline-key", f.read_text())

    def test_backends_and_frozen_inputs(self):
        from argparse import Namespace
        args = Namespace(backend="responses", model=MODEL, effort=EFFORT, run_id="offline",
                         ids=None, gpus=[2], supervisor_gpu=1)
        with patch.object(t2, "OUTPUT", self.root):
            dest, cfg = t2.prepare(args)
            self.assertEqual((dest/"policy.json").read_bytes(), (t2.T2/"policy.json").read_bytes())
            self.assertEqual(cfg["ids"], t2.BASE["ids"])
            self.assertNotIn("offline-key", (dest/"launch.json").read_text())
            with self.assertRaises(FileExistsError):
                t2.prepare(args)
        self.assertIs(t2.configure("codex", MODEL, EFFORT).base.run_codex, t2.CODEX)
        del os.environ["RECOVERY_API_KEY"]
        with self.assertRaisesRegex(ValueError, "RECOVERY_API_KEY"):
            t2.configure("responses", MODEL, EFFORT)


if __name__ == "__main__":
    unittest.main(verbosity=2)
