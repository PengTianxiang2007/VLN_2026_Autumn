"""Fixed v001 control rules. No lookup or writeback across episodes."""
from .memory import evidence, text, uniform


def require_evidence(row, ids):
    if not evidence(row["evidence"], ids):
        raise ValueError("A decision requires visual evidence")


def public(plan):
    return {k: v for k, v in plan.items() if k not in ("raw", "decoded")}


class Controller:
    def __init__(self, trace, monitor, strong, expert, max_moves):
        self.t, self.monitor = trace, monitor
        self.mem, self.call = monitor.memory, strong
        self.expert, self.max_moves = expert, max_moves

    def inspect(self, job, ctx, ids):
        """One bounded look-back, without increasing the eight-image request limit."""
        row = self.call(job, ctx, ids, self.t)
        if "inspect" not in row:
            return row, ids
        end = ctx["frame"]
        requested = evidence(row["inspect"], range(end+1))
        if not requested or len(requested) > 4:
            raise ValueError("Expected one to four earlier observations")
        priority = [end, *requested, *reversed(ids)]
        frames = sorted(list(dict.fromkeys(priority))[:8])
        self.t.event("retrieve", job=job, frame=end, requested=requested, frames=frames)
        return self.call(job, dict(ctx, retrieved=requested), frames, self.t), frames

    def context(self, plan, reviews, moves):
        t = self.t
        end = t.frame
        ids = self.mem.frames(t, end, extra=[reviews[-1]["observed_at"]] if reviews else [],
                              sampling=self.monitor.sampling)
        ctx = self.mem.context(t, end)
        ctx.update(frame=end, remaining=t.left, expert=self.expert.name,
                   available=list(self.expert.options), instruction=plan["instruction"],
                   actions=t.rows[-12:], pending=None if moves else public(plan),
                   recent_checks=reviews[-3:], physical_steps=moves,
                   remaining_recovery_steps=min(self.max_moves-len(moves), t.left-1))
        return ctx, ids

    def lock(self, plan, reviews):
        ctx, ids = self.context(plan, reviews, [])
        result, ids = self.inspect("target", ctx, ids)
        require_evidence(result, ids)
        if type(result["release"]) is not bool:
            raise ValueError("Expected release boolean")
        target = result["target"]
        if target is not None:
            idx = target["id"]
            if (type(idx) is not int or not 0 <= idx < len(self.mem.clauses)
                    or target["kind"] not in ("route", "stop")):
                raise ValueError("Unknown target")
            target = dict(id=idx, span=self.mem.clauses[idx]["span"], kind=target["kind"],
                          **{key: text(target[key]) for key in ("pass", "fail")})
        self.t.event("locked", target=target, release=result["release"], evidence=ids,
                     frame=self.t.frame, reason=result["reason"])
        return dict(target=target, release=result["release"], evidence=ids,
                    support=result["evidence"])

    def draft(self, plan, reviews, target, moves):
        ctx, ids = self.context(plan, reviews, moves)
        ctx["target"] = target
        row, ids = self.inspect("draft", ctx, ids)
        options = {"B": dict(instruction=plan["instruction"], history=[])}
        history = evidence(row["history"], ids)
        history = [i for i in history if i < self.t.frame][-7:]
        if row["rewrite"]:
            rewritten = text(row["rewrite"])
            # Independent request, no proposed intentions, selection or alarm rationale.
            check = self.call("verify", dict(original=self.mem.original, clauses=self.mem.clauses,
                                             remaining=rewritten, history=history,
                                             actions=self.t.rows[-12:]), ids, self.t)
            require_evidence(check, ids)
            if check["valid"] is True:
                options["C"] = dict(instruction=rewritten, history=[])
                if history and "D" in self.expert.options and check["history_ok"] is True:
                    options["D"] = dict(instruction=rewritten, history=history)
        physical = row["physical"]
        if physical and ctx["remaining_recovery_steps"] > 0:
            skill, action = physical["skill"], physical["action"]
            if (skill not in ("align", "return") or action not in ("forward", "left", "right")
                    or skill == "align" and action == "forward"):
                raise ValueError("Invalid recovery skill")
            require_evidence(physical, ids)
            physical = dict(skill=skill, action=action, expect=text(physical["expect"]),
                            exit=text(physical["exit"]), evidence=physical["evidence"])
            if len(moves) >= 2 and all(m["action"] == action for m in moves[-2:]) and (
                    self.t.similarity(self.t.frame, self.t.frame-2) > .99):
                physical = None
        else:
            physical = None
        requested = list(dict.fromkeys(o for o in row["probes"] if o in options))[:2]
        if moves and not requested:
            requested = ["C" if "C" in options else "B"]
        return dict(options=options, requested=requested, physical=physical, frames=ids)

    def choose(self, plan, reviews, target, moves, draft, proposals):
        ctx, _ = self.context(plan, reviews, moves)
        ids = draft["frames"]
        if not moves:
            proposals = {"A": plan, **proposals}
        ctx.update(target=target, options={k: public(v) for k, v in proposals.items()},
                   E=draft["physical"])
        decision = self.call("choose", ctx, ids, self.t)
        require_evidence(decision, ids)
        choice = decision["option"]
        for name in proposals:
            if decision["intent"].get(name) not in ("conflict", "supported", "unknown"):
                raise ValueError("Missing action interpretation")
        if not moves and decision["intent"]["A"] == "supported":
            return "A"
        if choice == "E" and draft["physical"]:
            return choice
        if choice == "abstain":
            return "abstain" if moves else "A"
        if choice not in proposals:
            raise ValueError("Controller chose an unavailable proposal")
        if choice != "A" and decision["intent"][choice] == "conflict":
            return "abstain" if moves else "A"
        return choice

    def development_options(self, plan, draft):
        """Uniform historical control and full-history replanning at a decision boundary."""
        options = dict(draft["options"])
        if "D" in options:
            d = options["D"]
            options["U"] = dict(instruction=d["instruction"],
                                history=uniform(range(self.t.frame), len(d["history"])))
        if self.expert.name == "asenavln" and plan["generated"]:
            options["F"] = dict(instruction=plan["instruction"], history=list(range(self.t.frame)))
        return options
