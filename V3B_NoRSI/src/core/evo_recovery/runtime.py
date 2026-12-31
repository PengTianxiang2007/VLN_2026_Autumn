"""Single-trajectory executor and development-only prefix replay."""
import json
from copy import deepcopy
from time import perf_counter

from . import ACTIONS, VERSION
from .control import Controller
from .memory import Trace, save
from .monitor import Monitor


class Episode:
    version = VERSION
    thumbnails = True

    def __init__(self, root, world, expert, local, strong, config):
        self.world, self.expert = world, expert
        self.local, self.strong, self.cfg = local, strong, config
        self.trace = Trace(root, config.budget, thumbnails=self.thumbnails)
        self.session = self.monitor = None
        self.policy_failure = None
        self.decisions = []
        self.probes = self.predictions = self.takeovers = self.external = self.native_calls = 0
        self.point = None

    def _monitor(self, restored=None):
        self.monitor = Monitor(self.trace, self.world.instruction, self.local, self.cfg.sampling,
                               restored=restored)
        self.control = Controller(self.trace, self.monitor, self.strong, self.expert, self.cfg.max_moves)

    def _predict(self, session, label):
        start = perf_counter()
        plan = session.propose(self.world.obs, self.trace.frame)
        self.predictions += 1
        probe = label != "native"
        if probe:
            self.probes += 1
        elif plan["generated"]:
            self.native_calls += 1
        plan["proposal_id"] = self.predictions
        self.trace.event("proposal", frame=self.trace.frame, option=label, plan=plan,
                         elapsed=perf_counter()-start)
        return plan

    def _commit(self, actor, action, proposal_id):
        t = self.trace
        if self.world.done or t.left <= 0 or actor == "external" and action == "stop":
            raise RuntimeError("Illegal action after terminal, budget, or external STOP")
        self.world.step(ACTIONS.index(action))
        t.observe(self.world.image(), actor, ACTIONS.index(action), proposal_id)
        if actor == "external":
            self.external += 1

    def _prefix(self, plan):
        digest = self.trace.prefix.copy()
        digest.update(json.dumps(plan, sort_keys=True, ensure_ascii=False).encode())
        digest.update(str(self.trace.left).encode())
        return digest.hexdigest()

    def _select(self, plan, reviews, target, moves, draft, forced):
        """A keeps the suspended generator. Adopt a chosen probe without regenerating."""
        before = self.session.fingerprint()
        pool, proposals = {}, {}
        try:
            for label in ([forced] if forced else draft["requested"]):
                spec = draft["options"][label]
                with self.expert.isolate():
                    session = self.expert.open(spec["instruction"], spec["history"], self.trace)
                    pool[label] = session
                    proposals[label] = self._predict(session, label)
                if before != self.session.fingerprint():
                    raise RuntimeError("Probe mutated the primary expert")
            choice = forced or self.control.choose(plan, reviews, target, moves, draft, proposals)
            self.trace.event("selection", frame=self.trace.frame, option=choice,
                             proposals={k: v["proposal_id"] for k, v in proposals.items()},
                             primary_unchanged=before == self.session.fingerprint())
            if choice in pool:
                self.session.close()
                self.session = pool.pop(choice)
                self.trace.event("adopt", frame=self.trace.frame, option=choice,
                                 history=draft["options"][choice]["history"],
                                 discarded=plan["actions"], selected=proposals[choice])
                return choice, proposals[choice]
            return choice, None
        finally:
            for candidate in pool.values():
                candidate.close()

    def _boundary(self, frame, kind):
        self.monitor.memory.boundaries.append(frame)
        self.monitor.memory.visit(frame, kind)

    def _decide(self, plan, reviews, locked, forced=None, first_draft=None):
        t = self.trace
        decided = perf_counter()
        start = t.frame
        target = locked["target"]
        trigger = next((r for r in reviews if r["verdict"] != "consistent"), reviews[-1])
        record = dict(observed_at=trigger["observed_at"], decided_at=trigger["decided_at"],
                      effective_at=start, target=target, evidence=locked["evidence"],
                      support=locked["support"],
                      budget=t.left, prefix=self._prefix(plan), proposal=plan["proposal_id"],
                      handoff_at=None, moves=[], version=self.version)
        moves = record["moves"]
        chosen, result = "A", plan
        if forced != "A" and (forced or not locked["release"]):
            while True:
                draft = first_draft or self.control.draft(plan, reviews, target, moves)
                first_draft = None
                if forced == "E" and not moves:
                    choice, candidate = "E", None
                else:
                    choice, candidate = self._select(plan, reviews, target, moves, draft,
                                                     forced if forced != "E" else None)
                if choice == "A":
                    break
                if not moves:
                    self.takeovers += 1
                    self._boundary(start, "takeover")
                    record["takeover_seconds"] = perf_counter()-t.start
                    t.event("takeover", frame=start, original_proposal=plan, target=target)
                if choice == "abstain":
                    chosen, result = "E", None
                    break
                if candidate:
                    chosen = "E" if moves else choice
                    result = candidate
                    record.update(handoff_at=t.frame, handoff_option=choice,
                                  expert_input=draft["options"][choice],
                                  predicted_chunk=candidate["actions"])
                    self._boundary(t.frame, "handoff")
                    break
                command = draft["physical"]
                if not command or len(moves) >= self.cfg.max_moves or t.left <= 1:
                    raise RuntimeError("Ineligible physical correction")
                t.event("expect", frame=t.frame, **command)
                self._commit("external", command["action"], None)
                moves.append(dict(frame=t.frame, **command))
                if self.world.done:
                    chosen, result = "E", None
                    break
                reviews = [self.monitor.moved(command["action"])]
        record.update(option=chosen, next_actor="expert" if result else "none",
                      control_seconds=perf_counter()-decided,
                      evidence_end=t.frame, discarded=plan["actions"] if chosen != "A" else [])
        self.decisions.append(record)
        t.event("decision", **record)
        return result

    def _branch(self, plan, reviews, label, point):
        """Only development runs may reconstruct a point. Never feed outcomes back."""
        t = self.trace
        if label == "A":
            locked = self.control.lock(plan, reviews)
            draft = self.control.draft(plan, reviews, locked["target"], [])
            draft["options"] = self.control.development_options(plan, draft)
            self.point = dict(prefix=self._prefix(plan), reviews=reviews, locked=locked,
                              draft=draft, memory=deepcopy(self.monitor.memory))
            save(t.root / "point.json", {k: v for k, v in self.point.items() if k != "memory"})
        else:
            if point["prefix"] != self._prefix(plan):
                raise ValueError("Replay prefix, proposal or remaining budget changed")
            self._monitor(deepcopy(point["memory"]))
            locked, reviews, draft = point["locked"], point["reviews"], point["draft"]
        return self._decide(plan, reviews, locked, label, draft)

    def _intervene(self, plan, reviews):
        locked = self.control.lock(plan, reviews)
        return self._decide(plan, reviews, locked)

    def run(self, label=None, point=None):
        """label is None online. A/B/C/D/E/F/U are one-shot development branches."""
        t, cfg = self.trace, self.cfg
        online = cfg.mode == "online"
        self.world.reset()
        self.expert.env = self.world.env
        t.observe(self.world.image())
        reason = "budget"
        acted = False
        try:
            if online or label == "A":
                self._monitor()
            self.session = self.expert.open(self.world.instruction, [], t)
            while t.left and not self.world.done:
                plan = self._predict(self.session, "native")
                while True:
                    reviews = []
                    if online or label == "A" and not acted:
                        reviews = self.monitor.check(plan, force=label == "A" and t.frame == cfg.at)
                    if label and not acted and t.frame == cfg.at:
                        plan = self._branch(plan, reviews, label, point)
                        acted = True
                    elif (online and reviews and self.takeovers < cfg.max_interventions
                          and not (self.decisions and self.decisions[-1].get('budget_fallback'))):
                        plan = self._intervene(plan, reviews)
                    else:
                        break
                    # A commits its EXACT outstanding action. A restart with an immediate
                    # STOP needs a new barrier before it may commit that STOP.
                    if not online or plan is None or plan["actions"][0] != "stop":
                        break
                    if self.decisions[-1]["option"] == "A":
                        break
                if plan is None:
                    reason = "policy_failure" if self.policy_failure else "recovery_abstained"
                    break
                action = plan["actions"][0]
                if label and not acted and action == "stop":
                    raise ValueError("Requested prefix is beyond native STOP")
                self._commit("expert", action, plan["proposal_id"])
                if action == "stop":
                    reason = plan["stop_source"] or "native"
                    break
            if label and not acted:
                raise ValueError("Development point not reached")
        finally:
            if self.session:
                self.session.close()
            if self.monitor:
                self.monitor.close()
        for i, row in enumerate(self.decisions):
            row["until"] = next((later["effective_at"] for later in self.decisions[i+1:]
                                 if later["option"] != "A"), t.frame)
        score = self.world.score()
        if self.policy_failure:
            score.update(success=0, spl=0.0, policy_failure=self.policy_failure)
        jobs = {}
        for job, seconds in t.calls:
            group = jobs.setdefault(job, dict(count=0, seconds=0.0))
            group["count"] += 1
            group["seconds"] += seconds
        result = dict(**score, stop_reason=reason, expert=self.expert.name, mode=cfg.mode,
                      branch=label, version=self.version, seed=cfg.seed, budget=cfg.budget,
                      steps=t.frame, external_moves=self.external, takeovers=self.takeovers,
                      zero_move=sum(d["option"] not in ("A", "E") for d in self.decisions),
                      probes=self.probes, native_calls=self.native_calls,
                      model_calls=len(t.calls), job_costs=jobs, seconds=perf_counter()-t.start,
                      instruction=self.world.instruction, decisions=self.decisions)
        save(t.root / "result.json", result)
        return result
