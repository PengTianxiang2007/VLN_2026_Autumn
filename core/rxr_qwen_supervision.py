"""Asynchronous, action-bounded Qwen supervision of a live RxR capture."""
import json
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock
from time import perf_counter

from core.rxr_node_deviation import uniform_eight
from experiments.crossing_checkpoint.rxr_qwen_direct.run_20261130_c01_c03_keep_current_01.run import ask
from experiments.deviation_progress.rxr30_v006.run_20261201_action_rules_pair30_01.run import judge


class QwenSupervision:
    """Selection, deduplication and semantic review each have an ordered worker.

    Only the navigation thread executes actions. A window releases its six frame
    slots after the semantic worker has processed it and all preceding windows.
    """
    window_size = 6

    def __init__(self, capture, config_path):
        self.capture = Path(capture)
        config_path = Path(config_path)
        self.config = json.loads(config_path.read_bytes())
        self.limit = self.window_size * self.config["max_windows_ahead"]
        if not isinstance(self.config["max_windows_ahead"], int) or self.limit < self.window_size:
            raise ValueError("max_windows_ahead must be a positive integer")
        self.prompts = {k: (config_path.parent / v).read_text()
                        for k, v in self.config["prompts"].items()}
        self.instruction = json.loads((self.capture / "episode.json").read_bytes())["instruction"].strip()
        self.folder = self.capture / "qwen_supervision"
        self.folder.mkdir()
        self.lock = Lock()
        self.frame = self.covered = -1
        self.in_flight = None
        self.terminal = None
        self.pending = deque()
        self.retained = []
        self.anchor = 0
        self.prefix = ""
        self.alarm = None
        self.window_count = self.comparisons = self.verdicts = self.waits = self.max_lead = 0
        self.action_wait_s = self.drain_s = 0.0

    def __enter__(self):
        self.log = (self.folder / "events.jsonl").open("x", buffering=1)
        self.select_worker = ThreadPoolExecutor(1, thread_name_prefix="rxr-select")
        self.dedup_worker = ThreadPoolExecutor(1, thread_name_prefix="rxr-dedup")
        self.review_worker = ThreadPoolExecutor(1, thread_name_prefix="rxr-review")
        self.start = perf_counter()
        return self

    def _log_locked(self, kind, **fields):
        event = dict(kind=kind, seconds=perf_counter()-self.start, robot_frame=self.frame,
                     in_flight_to=self.in_flight, reviewed_through=self.covered, **fields)
        self.log.write(json.dumps(event, ensure_ascii=False) + "\n")
        return event

    def _select(self, frames):
        labels = [str(i) for i in range(1, len(frames) + 1)]
        photos = [(f"Photo {label}", frame) for label, frame in zip(labels, frames)]
        row = ask(self.config, self.prompts["select"], self.capture, photos, labels + ["NONE"])
        frame = None if row["answer"] == "NONE" else frames[int(row["answer"]) - 1]
        with self.lock:
            self._log_locked("selection", frames=frames, candidate=frame, **row)
        return frame

    def _dedup(self, selection):
        candidate = selection.result()
        if candidate is None:
            return None
        if self.retained:
            previous = self.retained[-1]
            row = ask(self.config, self.prompts["dedup"], self.capture,
                      [("PREVIOUS", previous), ("CURRENT", candidate)], ["same", "different"])
            self.comparisons += 1
            with self.lock:
                self._log_locked("dedup", previous=previous, current=candidate, **row)
            if row["answer"] == "same":
                return None
        self.retained.append(candidate)
        return candidate

    def _review(self, dedup, start, end, terminal):
        candidate = dedup.result()
        nodes = [candidate] if candidate is not None else []
        if terminal and end != candidate:
            nodes.append(end)
        for node in nodes:
            if node == self.anchor or self.alarm is not None:
                continue
            frames = list(dict.fromkeys(uniform_eight(self.anchor, node)))
            row = judge(self.config, self.prompts["verdict"], self.instruction, self.prefix,
                        self.capture, frames)
            self.verdicts += 1
            with self.lock:
                event = self._log_locked("verdict", A=self.anchor, B=node, window_end=end, **row)
                if row["deviated"]:
                    self.alarm = {k:event[k] for k in ("A", "B", "robot_frame", "in_flight_to", "seconds")}
                else:
                    self.prefix = row["committed_progress"]
                    self.anchor = node
        with self.lock:
            if start != self.covered + 1:
                raise RuntimeError("Non-contiguous window acknowledgement")
            self.covered = end
            self._log_locked("window_complete", first=start, last=end)

    def arrived(self, frame):
        """Record the just-completed action before PNG encoding or Qwen submission."""
        with self.lock:
            if frame != self.frame + 1:
                raise RuntimeError("Non-contiguous action boundaries")
            self.frame, self.in_flight = frame, None
            lead = frame - self.covered
            if lead > self.limit:
                raise RuntimeError(f"Navigation exceeded the {self.limit}-frame limit")
            self.max_lead = max(self.max_lead, lead)
            self._log_locked("frame")

    def observed(self, frame, terminal):
        """Called after the entire observation and pose have been recorded."""
        if terminal:
            self.terminal = frame
        if (frame + 1) % self.window_size and not terminal:
            return
        first = frame // self.window_size * self.window_size
        frames = list(range(first, frame + 1))
        self.window_count += 1
        with self.lock:
            self._log_locked("window_submitted", first=first, last=frame, terminal=terminal)
        selected = self.select_worker.submit(self._select, frames)
        retained = self.dedup_worker.submit(self._dedup, selected)
        ack = self.review_worker.submit(self._review, retained, first, frame, terminal)
        self.pending.append((first, ack))

    def before_action(self, frame):
        """Apply backpressure just before env.step, even inside a policy action batch."""
        while self.pending:
            first, ack = self.pending[0]
            if ack.done():
                ack.result()
            elif frame - first + 1 >= self.limit:
                with self.lock:
                    self._log_locked("wait_start", oldest_window=first)
                started = perf_counter()
                ack.result()
                elapsed = perf_counter() - started
                self.waits += 1
                self.action_wait_s += elapsed
                with self.lock:
                    self._log_locked("wait_end", oldest_window=first, waited_s=elapsed)
            else:
                break
            self.pending.popleft()
        with self.lock:
            self.in_flight = frame + 1

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            if exc_type is None:
                if self.terminal is None:
                    raise RuntimeError("Missing native terminal observation")
                started = perf_counter()
                for _, ack in self.pending:
                    ack.result()
                self.drain_s = perf_counter() - started
                if self.covered != self.terminal:
                    raise RuntimeError("Terminal window was not acknowledged")
                nodes = sorted(set(self.retained) | {self.terminal})
                result = dict(terminal=self.terminal, nodes=nodes, retained=self.retained,
                              windows=self.window_count, comparisons=self.comparisons, verdicts=self.verdicts,
                              first_alarm=self.alarm, last_confirmed_node=self.anchor, completed_prefix=self.prefix,
                              max_lead_frames=self.max_lead, limit_frames=self.limit, action_waits=self.waits,
                              action_wait_s=self.action_wait_s, terminal_wait_s=self.drain_s,
                              wall_s=perf_counter()-self.start)
                (self.folder / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False)+"\n")
        finally:
            for worker in (self.select_worker, self.dedup_worker, self.review_worker):
                worker.shutdown(wait=True, cancel_futures=exc_type is not None)
            self.log.close()
