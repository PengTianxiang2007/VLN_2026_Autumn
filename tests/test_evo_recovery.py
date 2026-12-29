"""CPU integration tests for the non-RSI controller. No Habitat or model server."""
import io
import json
import os
import sys
from threading import Event
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from core.evo_recovery import VERSION
from core.evo_recovery.evaluation import attribute, paired_gain, report
from core.evo_recovery.experts import proposal
from core.evo_recovery.memory import Memory, Trace, save
from core.evo_recovery.monitor import Monitor
from core.evo_recovery.models import Client
from scripts.run_evo_recovery import run_case


class Picture:
    def __init__(self, frame):
        self.frame = frame

    def resize(self, size):
        return self

    def tobytes(self):
        return bytes([self.frame]*10)

    def save(self, path, **kw):
        path.write_bytes(self.tobytes())


class World:
    env = None
    instruction = "Pass the door. Stop."

    def reset(self):
        self.obs = 0
        self.done = False
        self.actions = []

    def step(self, action):
        assert not self.done
        self.actions.append(action)
        self.obs += 1
        self.done = action == 0

    def image(self):
        return Picture(self.obs)

    def score(self):
        return dict(scene="test", episode_id="1", success=int(self.done), spl=float(self.done))


class Expert:
    name, options = "asenavln", ("B", "C", "D")
    isolate = staticmethod(nullcontext)

    def open(self, instruction, history, trace):
        class Session:
            closed, step = False, 0

            def fingerprint(self):
                return (self.closed, self.step)

            def close(self):
                self.closed = True

            def propose(self, obs, frame):
                assert not self.closed and obs == frame
                self.step += 1
                if frame >= 3 and (instruction != "Next door. Stop." or self.step > 1):
                    return proposal([0], instruction, [frame], True, stop_source="native")
                return proposal([1, 1], instruction, history+[frame], True)
        return Session()


class Scripted:
    def __init__(self, choice="A"):
        self.choice = choice
        self.jobs = []

    def __call__(self, job, payload, ids, trace):
        self.jobs.append(job)
        assert all(0 <= i <= trace.frame and trace.image(i).exists() for i in ids)
        assert all(k not in payload for k in ("success", "episode_id", "scene", "spl", "position"))
        if job == "split":
            return dict(parts=[dict(span=World.instruction, relation="enter", check="pass")])
        if job == "select":
            return {"frame": None}
        if job == "monitor":
            return dict(verdict="conflict", updates=[], evidence=ids[-1:], goal="unknown",
                        fact="possible wrong turn")
        if job == "target":
            return dict(release=False, evidence=ids[-1:], reason="uncertain",
                        target={"id": 0, "kind": "route", "pass": "passed", "fail": "wrong"})
        if job == "draft":
            return dict(probes=["B", "C"], history=ids[:1], rewrite="Next door. Stop.",
                        physical=dict(skill="align", action="right", expect="door", exit="aligned",
                                      evidence=ids[-1:]))
        if job == "verify":
            return dict(valid=True, history_ok=True, evidence=ids[-1:])
        if job == "choose":
            choice = self.choice if "A" in payload["options"] else "C"
            return dict(option=choice, evidence=ids[-1:],
                        intent={k: "conflict" if k == "A" and choice != "A" else "supported"
                                for k in payload["options"]})
        raise AssertionError(job)


def cfg(mode="online", **overrides):
    data = dict(mode=mode, seed=100, expert="asenavln", version=VERSION, benchmark="opennav100",
                budget=10, max_interventions=1, max_moves=2, sampling="evidence", ids=["1"],
                at=2, branches="BCDEFU")
    return SimpleNamespace(**dict(data, **overrides))


class TestRecovery(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root, self.world = Path(tmp.name), World()

    def case(self, config, client, group="run"):
        root = self.root / group
        root.mkdir()
        save(root / "launch.json", vars(config))
        return run_case(config, root / "episode-1", self.world, Expert(), client, client)

    def test_release_vs_restart_and_stop_barrier(self):
        self.case(cfg("native"), None, "base")
        baseline = self.world.actions
        client = Scripted()
        score = self.case(cfg(), client)
        self.assertEqual(baseline, self.world.actions)
        self.assertEqual((score["takeovers"], score["probes"]), (0, 2))
        self.assertEqual(client.jobs.count("monitor"), 1)
        self.assertEqual(score["decisions"][0]["discarded"], [])
        comparison = report(self.root/"run", self.root/"base")["results"]["online"]
        self.assertEqual(comparison["rescued"], 0)
        client = Scripted("B")
        reset = self.case(cfg(), client, "reset")
        self.assertEqual((reset["zero_move"], reset["takeovers"]), (1, 1))
        self.assertEqual(client.jobs.count("monitor"), 2)
        self.assertEqual(self.world.actions, baseline)
        self.assertEqual(reset["decisions"][0]["discarded"], ["stop"])

    def test_budget_is_shared_with_realignment(self):
        r = self.case(cfg(budget=5), Scripted("E"))
        self.assertEqual(self.world.actions, [1, 1, 1, 3, 1])
        self.assertEqual((r["steps"], r["external_moves"], r["stop_reason"]), (5, 1, "budget"))
        d = r["decisions"][0]
        self.assertEqual((d["effective_at"], d["handoff_at"], d["handoff_option"]), (3, 4, "C"))

    def test_pairs_and_blind_attribution(self):
        self.case(cfg("pairs"), Scripted())
        def judge(job, payload, ids, clip):
            self.assertEqual(job, "judge")
            for key in ("actor", "option", "success", "plan", "reason", "alarm"):
                self.assertNotIn(key, json.dumps(payload))
            return dict(fact="crossed", outcome="pass", at=3, evidence=[2, 3])
        r = report(self.root/"run", judge=judge, log=io.StringIO())
        self.assertEqual(set(r["results"]), set("ABCDEFU"))
        self.assertEqual(r["results"]["E"]["outcomes"], {"external": 1})
        self.assertEqual(r["results"]["E"]["gain"]["delta_bounds"], [-1, -1])
        self.assertEqual(r["results"]["B"]["gain"]["delta_bounds"], [0, 0])

    def test_mismatched_replay_rejected(self):
        step = self.world.step
        self.world.step = lambda action: (step(action), setattr(self.world, "instruction", "Other."))
        with self.assertRaisesRegex(ValueError, "Replay prefix"):
            self.case(cfg("pairs"), Scripted())

    def test_late_alert_refreshes_current_view_without_future_frames(self):
        ready = Event()
        trace = Trace(self.root, 12)
        checks = []
        def client(job, payload, ids, log):
            if job == "monitor":
                self.assertTrue(ready.wait(5))
                checks.append((ids[-1], max(r["frame"] for r in payload["actions"])))
            return Scripted()(job, payload, ids, log)
        monitor = Monitor(trace, World.instruction, client)
        try:
            trace.observe(Picture(0))
            for frame in range(1, 8):
                trace.observe(Picture(frame), "expert", 1)
                if frame == 5:
                    self.assertFalse(monitor.check({"actions": ["forward"]}))
            ready.set()
            rows = monitor.check({"actions": ["stop"]})
            self.assertEqual(checks, [(5, 5), (7, 7)])
            self.assertEqual(rows[0]["observed_at"], 5)
            self.assertEqual(rows[0]["decided_at"], 7)
        finally:
            ready.set()
            monitor.close()

    def test_retry_retrieval_and_refusal_of_future_reference(self):
        base = Scripted()
        def inspect(job, ctx, ids, log):
            if job == "target" and "retrieved" not in ctx:
                return {"inspect": [0]}
            return base(job, ctx, ids, log)
        self.case(cfg(), inspect)
        def invalid(job, ctx, ids, log):
            if job == "target":
                return {"inspect": [log.frame+1]}
            return base(job, ctx, ids, log)
        with self.assertRaisesRegex(ValueError, "Evidence"):
            self.case(cfg(), invalid, group="bad")

    def test_no_opportunity_is_unknown(self):
        decision = dict(target={"id": 0}, effective_at=0, until=0, evidence=[0])
        self.assertEqual(attribute(decision, "", [{}], None, None)["outcome"], "unknown")
        a = dict(target="g", prefix="one", frame=0, outcome="unknown")
        b = dict(a, outcome="pass")
        self.assertEqual(paired_gain([("a", "x", a, b)])["delta_bounds"], [0, 1])

    def test_stateless_model_requests(self):
        trace = Trace(self.root, 2)
        trace.observe(Picture(0))
        requests = MagicMock()
        post = requests.Session.return_value.__enter__.return_value.post
        post.return_value.status_code = 200
        post.return_value.json.side_effect = [
            {"choices": [{"finish_reason": "stop", "message": {"content": '{"frame":0}'}}]},
            {"model": "test", "status": "completed", "output": [{"type": "message",
             "content": [{"type": "output_text", "text": '{"release":true}'}]}]}]
        with patch.dict(sys.modules, requests=requests), patch.dict(os.environ, RECOVERY_API_KEY="dummy-secret"):
            local = Client("http://localhost/v1/chat/completions", "test")
            strong = Client("https://example.invalid/v1/responses", "test", responses=True)
            self.assertEqual(local("select", {}, [0], trace)["frame"], 0)
            self.assertTrue(strong("target", {}, [0], trace)["release"])
        chat, remote = [call.kwargs["json"] for call in post.call_args_list]
        self.assertEqual(chat["messages"][1]["content"][-1]["type"], "image_url")
        self.assertEqual(chat["structured_outputs"]["json"]["required"], ["frame"])
        self.assertFalse(remote["store"])
        self.assertEqual(remote["input"][0]["content"][-1]["type"], "input_image")
        self.assertNotIn("dummy-secret", (self.root/"events.jsonl").read_text())

    def test_reopen_dependent_clauses_and_forbid_future(self):
        mem = Memory("Enter. Stop.", [dict(span=s, check=s, relation="ordered")
                                       for s in ("Enter.", "Stop.")])
        base = dict(evidence=[1], goal="unknown", verdict="consistent", fact="seen")
        updates = [dict(id=i, status="confirmed", support=[1]) for i in range(2)]
        mem.update(dict(base, updates=updates), [0, 1], 1, "window")
        reopen = dict(id=0, status="disputed", contradict=[3])
        with self.assertRaises(ValueError):
            mem.update(dict(base, updates=[reopen]), [1, 2], 2, "window")
        mem.update(dict(base, updates=[reopen]), [1, 3], 3, "window")
        self.assertEqual([x["status"] for x in mem.clauses], ["disputed", "pending"])
        self.assertEqual(mem.current()["support"], [1])
        self.assertEqual(mem.current()["contradict"], [3])


if __name__ == "__main__":
    unittest.main()
