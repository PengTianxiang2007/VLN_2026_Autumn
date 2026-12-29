"""v002: bind a deviation claim to a visible transition, then check it out of context."""
from .models import Client
from .monitor import Monitor


_COMMON = """Read original in order. Frames are chronological front views. An action leading to
frame N was executed BEFORE that view. Judge only the latest interval. proposed_stop=true
means a pending STOP, not an action. Explain the two views in ONE short fact.
Use before and after as real frame IDs bracketing the change. If only one supports a
claim use the same ID twice. Cite a local pair from first-1 through current for motion;
end at the forward move that reveals the violation, not a later turn. Cite current for STOP.
Earlier non-contiguous images are references only. Ground a reference in what is visible:
an identifiable route choice, named landmark, obstruction, or endpoint condition.
Seeing an exit, rotating, facing a wall, temporarily losing sight of a goal, a heading
correction, or not having reached a later instruction yet do not prove a wrong path.
A turn direction only applies at its stated landmark and in the original travel frame.
'wrong_exit' means moving through an incompatible branch; 'bypassed' means visibly
passing a required turn or stopping place; 'backtrack' means reversing a required
traversal, not intentionally returning; 'blocked' needs repeated forward attempts
with no progress at a visible obstacle. 'premature_stop' requires a pending STOP and
positive evidence of a violated endpoint requirement, not mere uncertainty.
Otherwise use 'none'. motion describes the cited interval. grounded is true only when
you see what identifies the route choice or endpoint. Use consistent for compatible
ongoing travel (including orientation), uncertain when evidence is ambiguous, conflict
only for an observed violation. goal is independent endpoint evidence."""
_REVIEW = _COMMON + """
First localize which ORIGINAL words apply, then describe what was actually done.
Progress is provisional. Choose the clause that this evidence tests. For progress use
'confirm' only if the entire active clause was met, 'advance' for partial progress,
'reopen' only for a directly refuted previously confirmed clause, else 'keep'.
For junction give a frame with distinct traversable alternatives or null. Do not
repeat a previous junction while rotating. landmark names a visible reference or is empty."""
_VERIFY = _COMMON + """
Fresh assessment. Find the strongest plausible on-route explanation first. Decide whether
it fits ALL views, including the most recent one. Check ordinal landmarks and timing.
If the supposed mistake is just preparation to turn or a look-around, use consistent.
Independently identify the single instruction clause implicated and the visible event.
Never infer a conflict just because a final object is not in view."""


class GroundedClient(Client):
    def protocol(self, job, ids, payload):
        if job not in ("monitor", "verify"):
            return super().protocol(job, ids, payload)
        def choice(*values):
            return {"enum": list(values)}
        frame = choice(*ids)
        props = dict(clause=choice(*(c["id"] for c in payload["clauses"])),
                     before=frame, after=frame, fact={"type":"string"},
                     motion=choice("advanced", "stationary", "rotation", "unclear"),
                     grounded={"type":"boolean"},
                     issue=choice("wrong_exit", "bypassed", "backtrack", "blocked",
                                  "premature_stop", "none"),
                     goal=choice("supported","unknown","contradicted"),
                     verdict=choice("consistent","uncertain","conflict"))
        if job == "monitor":
            props.update(progress=choice("keep","advance","confirm","reopen"),
                         junction=choice(None,*ids),landmark={"type":"string"})
        return (_REVIEW if job == "monitor" else _VERIFY,
                dict(type="object", properties=props, required=list(props), additionalProperties=False))


def displayed(trace, start, end, memory):
    """Keep all new views and their immediate predecessor before adding older evidence."""
    ids = set(range(max(0,start-1),end+1))
    current = memory.current()
    references = [memory.nodes[-1] if memory.nodes else None, current["start"],
                  *reversed(current["support"]), 0]
    for i in references:
        if len(ids)>=8:
            break
        if i is not None and 0 <= i < start:
            ids.add(i)
    assert max(ids)==end and len(ids)<=8
    return sorted(ids)


def admissible(row, trace, ids, start, end, reason):
    """Return an auditable reason code. No dataset labels, scene IDs or world poses."""
    a,b = row["before"],row["after"]
    if row["verdict"]=="consistent" or row["issue"]=="none":
        return "no_contradiction"
    if a not in ids or b not in ids or a>b or b<start or b>end:
        return "stale_or_reversed"
    if not row["grounded"]:
        return "no_visual_reference"
    if row["issue"]=="premature_stop":
        if reason!="stop" or b!=end or row["goal"]!="contradicted":
            return "no_endpoint_contradiction"
        return "candidate"
    if a==b:
        return "single_view"
    if a<start-1:
        return "nonlocal_pair"
    actions = [x["executed"] for x in trace.rows[max(a+1,start):b+1]]
    if "forward" not in actions:
        return "no_new_forward"
    if row["issue"]=="blocked":
        if (row["motion"]!="stationary" or actions[-3:]!=["forward"]*3
                or trace.similarity(b,b-3)<=.995):
            return "unproven_stall"
    elif (row["motion"]!="advanced" or actions[-1]!="forward"
          or trace.similarity(a,b)>.995):
        return "no_translation_evidence"
    return "candidate"


def arbitrate(first, second):
    """Both readings must locate the same problem in the same original clause."""
    if first["clause"]!=second["clause"] or first["issue"]!=second["issue"]:
        return None,"different_claim"
    if first["issue"]!="premature_stop" and max(first["before"],second["before"]) >= min(
            first["after"],second["after"]):
        return None,"different_interval"
    if first["verdict"]==second["verdict"]=="conflict":
        return "conflict","corroborated"
    return "uncertain","ambiguous"


class GroundedMonitor(Monitor):
    """Synchronous archive reader using the same action boundaries as v001."""
    def _send(self, end, proposal, reason):
        super()._send(end, proposal, reason)
        self.pending[-1][1].result()
        self.trace.event("progress", frame=end, clauses=self.memory.clauses)

    def _review(self, start, end, proposal, reason):
        t, mem = self.trace, self.memory
        assert t.frame == end and 0 <= start <= end
        ids = displayed(t, start, end, mem)
        # Keep the plan in the audit trail. Only STOP intent is relevant to this
        # assessment of completed movement. Navigation proposals are not observations.
        base = dict(original=mem.original, first=start, current=end,
                    proposed_stop=reason=="stop",
                    actions=[(x["frame"],x["executed"]) for x in t.rows[start:end+1]],
                    clauses=[dict(id=c["id"],span=c["span"]) for c in mem.clauses])
        context = dict(base, active=mem.current()["id"],
                       progress=[c["status"] for c in mem.clauses],
                       references=[dict(frame=v["frame"],landmarks=v["landmarks"])
                                   for v in mem.visits[-3:] if v["landmarks"]])
        row = self.client("monitor", context, ids, t)
        gate = admissible(row,t,ids,start,end,reason)
        alarm = check = None
        if gate=="candidate":
            # The fresh context has no previous warnings, progress, model reasoning,
            # verdict, proposal queue, branch identity or expert identifier.
            check = self.client("verify", base, ids, t)
            reject = admissible(check,t,ids,start,end,reason)
            if reject=="candidate":
                alarm,gate = arbitrate(row,check)
            else:
                gate = "verify_" + reject
        refs = sorted(set((row["before"],row["after"])))
        node = self._record_place(row, start, end, reason)
        changes = self._progress(row, alarm, start, refs)
        observation = dict(verdict=row["verdict"], fact=row["fact"], goal=row["goal"],
                           evidence=refs, updates=changes)
        state = mem.update(observation, ids, end, reason)
        result = dict(observed_at=end, window_end=end, decided_at=t.frame, node=node,
                      first=start, reason=reason, issue=row["issue"], clause=row["clause"],
                      alarm_verdict=alarm, gate=gate, verification=check, **state)
        t.event("review", **result)
        return result

    def _record_place(self, row, start, end, reason):
        t, mem = self.trace, self.memory
        node = row["junction"]
        if node is not None:
            earlier = mem.nodes[-1] if mem.nodes else None
            if node < start or (earlier is not None and
                     (not any(r["executed"]=="forward" for r in t.rows[earlier+1:node+1])
                      or t.similarity(node, earlier)>.985)):
                node = None
        if node is not None:
            mem.nodes.append(node)
        if node is not None or reason in ("turn","possible_stall","stop") or row["landmark"].strip():
            # Only label the current observation with its observed landmark.
            if node is not None and node!=end:
                mem.visit(node,"junction")
            landmark = row["landmark"].strip()[:90]
            mem.visit(end, "junction" if node==end else reason,
                      dict(landmarks=[landmark] if landmark else [], evidence=[end]), [end])
        return node

    def _progress(self, row, alarm, start, refs):
        mem = self.memory
        idx, request = row["clause"],row["progress"]
        if request=="keep":
            return []
        if max(refs)>=start and row["before"]<=row["after"]:
            if request=="reopen" and alarm=="conflict" and mem.clauses[idx]["status"]=="confirmed":
                return [dict(id=idx,status="disputed",support=[],contradict=refs)]
            if (request in ("confirm","advance") and idx==mem.current()["id"]
                    and mem.clauses[idx]["status"]!="confirmed" and row["verdict"]=="consistent"
                    and (request=="advance" or row["grounded"])):
                return [dict(id=idx,status="confirmed" if request=="confirm" else "tentative",
                             support=refs,contradict=[])]
        self.trace.event("ignored_update", frame=self.trace.frame, clause=idx, request=request)
        return []
