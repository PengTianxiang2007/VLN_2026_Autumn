"""Ordered, bounded reviews. Only the navigation thread can commit a physical action."""
from collections import deque
from concurrent.futures import ThreadPoolExecutor

from .memory import Memory


class Monitor:
    def __init__(self, trace, original, client, sampling="evidence", restored=None):
        self.trace, self.client, self.sampling = trace, client, sampling
        self.sent = trace.frame if restored is not None else -1
        if restored is None:
            parts = client("split", {"instruction": original}, [], trace)["parts"]
            restored = Memory(original, parts)
        self.memory = restored
        self.pending = deque()
        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="episode-review")

    def _review(self, start, end, proposal, reason):
        t, mem = self.trace, self.memory
        window = list(range(start, end+1))
        candidate = None
        if window:
            candidate = self.client("select", {}, window, t)["frame"]
            if candidate is not None and (type(candidate) is not int or candidate not in window):
                raise ValueError("Selection outside the submitted window")
        if candidate is not None and mem.nodes:
            match = self.client("dedup", {}, [mem.nodes[-1], candidate], t)["same"]
            if type(match) is not bool:
                raise ValueError("Invalid deduplication")
            if match:
                candidate = None
        if candidate is not None:
            mem.nodes.append(candidate)
        # The decision concerns the END of the window. A retained earlier node is
        # evidence, never backdate a conclusion based on later frames to that node.
        ids = mem.frames(t, end, extra=[candidate, mem.reviewed], sampling=self.sampling)
        rows = t.rows[min(start, end):end+1]
        turns = [r["frame"] for r in rows if r["executed"] in ("left", "right")]
        if candidate is not None and candidate != end:
            mem.visit(candidate, "junction")
        context = mem.context(t, end)
        context.update(actions=rows, pending=proposal, reason=reason, junction=candidate,
                       turns=turns, remaining=t.budget-end)
        row = self.client("monitor", context, ids, t)
        arrived = t.frame
        if row.get("visit"):
            refs = row["visit"].get("evidence", [])
            for exit_ in row["visit"].get("exits", []):
                if exit_["state"] == "traversed" and not any(
                        r["executed"] == "forward" for r in t.rows[min(refs, default=end)+1:end+1]):
                    exit_["state"] = "seen"
        verdict = mem.update(row, ids, end, reason)
        if not row.get("visit"):
            if candidate == end:
                mem.visit(end, "junction")
            elif turns and (candidate is None or turns[-1] > candidate):
                mem.visit(turns[-1], "turn")
            elif reason == "stop" or verdict["verdict"] == "conflict":
                mem.visit(end, reason)
        result = dict(observed_at=end, window_end=end, decided_at=arrived, node=candidate,
                      first=start, reason=reason, **verdict)
        t.event("review", **result)
        return result

    def _send(self, end, proposal, reason):
        first = self.sent+1
        self.pending.append((first, self.worker.submit(self._review, first, end, proposal, reason)))
        self.sent = end

    def check(self, proposal, force=False):
        """Poll before env.step even in the middle of a cached action chunk."""
        end = self.trace.frame
        stopping = proposal["actions"][0] == "stop"
        barrier = stopping or force
        reason = None
        if end > self.sent and end > 0:
            previous = self.trace.rows[end]["executed"]
            if previous in ("left", "right") and previous != proposal["actions"][0]:
                reason = "turn"
            elif (end > 1 and previous == self.trace.rows[end-1]["executed"] == "forward"
                  and self.trace.similarity(end, end-2) > .995):
                reason = "possible_stall"
        if barrier or reason or end-self.sent >= 6:
            self._send(end, proposal, "stop" if stopping else "checkpoint" if force else reason or "window")
        results = []
        while self.pending:
            first, job = self.pending[0]
            if not (barrier or job.done() or end-first+1 >= 12 or len(self.pending) > 2):
                break
            row = job.result()
            self.pending.popleft()
            results.append(row)
            if row["verdict"] != "consistent":
                barrier = True
                if end > self.sent:
                    self._send(end, proposal, "refresh")
        if force or any(r["verdict"] != "consistent" for r in results):
            return results
        if stopping and results[-1]["goal"] != "supported":
            return results
        return []

    def moved(self, action):
        """Recovery is synchronous. Incorporate each real move before deciding again."""
        if self.pending:
            raise RuntimeError("Cannot interleave recovery and queued reviews")
        frame = self.trace.frame
        result = self._review(self.sent+1, frame, None, "physical_" + action)
        self.sent = frame
        return result

    def close(self):
        self.worker.shutdown(wait=True)
        while self.pending:
            self.pending.popleft()[1].result()
        self.trace.event("memory", **self.memory.snapshot())
