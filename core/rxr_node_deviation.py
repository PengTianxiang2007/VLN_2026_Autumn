"""Causal checkpoint arrival and instruction-progress tracking for RxR."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Arrival:
    node: str
    frame: int


class ArrivalDetector:
    def __init__(self):
        self.last_frame = -1
        self.previous_hit = None
        self.current_node = None

    def push(self, frame, node, cosine):
        if frame <= self.last_frame:
            raise ValueError("Frame indices must increase")
        hit = node if cosine > 0.8 else None
        confirmed = (hit is not None and hit == self.previous_hit
                     and frame == self.last_frame + 1 and hit != self.current_node)
        self.last_frame, self.previous_hit = frame, hit
        if confirmed:
            self.current_node = hit
            return Arrival(hit, frame)
        return None


def uniform_eight(start, end):
    """Eight nearest chronological frame indices, including both endpoints."""
    if not 0 <= start <= end:
        raise ValueError("Invalid interval")
    return [start + (i * (end - start) + 3) // 7 for i in range(8)]


class ProgressTracker:
    def __init__(self, instruction, node_map):
        self.instruction = instruction
        self.node_map = node_map
        self.anchor = Arrival("START", 0)
        self.progress = "No instruction steps confirmed yet."
        self.deviated = False

    def review(self, arrival, judge):
        """Judge receives only this interval. Commit progress after a valid on-route reply."""
        if self.deviated or arrival.frame <= self.anchor.frame or arrival.node == self.anchor.node:
            raise ValueError("Invalid review transition")
        slots = uniform_eight(self.anchor.frame, arrival.frame)
        initial = self.anchor.node == "START"
        context = dict(instruction=self.instruction, node_map=self.node_map,
                       A=self.anchor.node, B=arrival.node, progress_at_A=self.progress,
                       frames=slots)
        reply = judge(context)
        if reply == "偏航":
            self.deviated = True
            return reply
        if "\n" in reply or "\r" in reply:
            raise ValueError("Expected a single-line verdict")
        fields = reply.split("|")
        if len(fields) != (2 if initial else 3) or fields[0] != "未偏航" or not fields[-1].strip():
            raise ValueError("Invalid on-route response")
        if not initial and fields[1] not in self.node_map["nodes"][self.anchor.node]["branches"]:
            raise ValueError("Unknown outgoing branch at A")
        self.anchor = arrival
        self.progress = fields[-1].strip()
        return reply
