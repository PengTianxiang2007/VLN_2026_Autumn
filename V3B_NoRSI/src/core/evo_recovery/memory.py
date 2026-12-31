"""Append-only episode record and the separate, revisable state of the monitor."""
import hashlib
import json
import re
import threading
from copy import deepcopy
from time import perf_counter

from . import ACTIONS


def save(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


def uniform(ids, limit):
    if len(ids) <= limit:
        return list(ids)
    if limit == 1:
        return [ids[-1]]
    return [ids[round(i * (len(ids) - 1) / (limit - 1))] for i in range(limit)]


def evidence(ids, shown):
    if not isinstance(ids, list) or any(type(i) is not int or i not in shown for i in ids):
        raise ValueError("Evidence must cite only displayed observations")
    return sorted(set(ids))


def text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Expected nonempty text")
    return value.strip()


class Trace:
    """Only RGB and public observations are exposed to readers. No Habitat handles."""
    def __init__(self, root, budget, *, thumbnails=True):
        self.root, self.budget = root, budget
        (root / "rgb").mkdir(parents=True)
        self.start = perf_counter()
        self.rows, self.thumbs = [], [] if thumbnails else None
        self.lock = threading.Lock()
        self.calls = []
        self.prefix = hashlib.sha256()

    @property
    def frame(self):
        return len(self.rows) - 1

    @property
    def left(self):
        return self.budget - self.frame

    def image(self, i):
        if type(i) is not int or not 0 <= i <= self.frame:
            raise IndexError("Frame outside this episode prefix")
        return self.root / "rgb" / f"{i:04d}.png"

    def event(self, kind, **data):
        with self.lock:
            row = dict(kind=kind, seconds=perf_counter()-self.start, **data)
            with (self.root / "events.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
            if kind == "inference":
                self.calls.append((data["job"], data["elapsed"]))

    def observe(self, image, actor="start", action=None, proposal_id=None):
        frame = self.frame + 1
        if (action is None) != (frame == 0) or frame > self.budget:
            raise ValueError("Invalid action boundary")
        name = f"rgb/{frame:04d}.png"
        image.save(self.root / name, compress_level=1)
        if self.thumbs is not None:
            self.thumbs.append(image.resize((12, 8)).tobytes())
        self.prefix.update(bytes([255 if action is None else action]))
        self.prefix.update(image.tobytes())
        row = dict(frame=frame, actor=actor, executed=None if action is None else ACTIONS[action],
                   observation_ref=name, proposal_id=proposal_id, budget=self.budget-frame,
                   pose_source="visual_only", motion_evidence=[frame-1, frame] if frame else [])
        self.rows.append(row)
        self.event("observation", **row)

    def similarity(self, a, b):
        # Cheap appearance nomination only. Never infer a traversal or a pose from it.
        x, y = self.thumbs[a], self.thumbs[b]
        return 1 - sum(abs(i-j) for i, j in zip(x, y)) / (255 * len(x))


class Memory:
    """One writer, ordered observation windows. Readers join the writer before control."""
    def __init__(self, original, parts):
        self.original = original
        self.clauses = []
        for i, part in enumerate(parts):
            self.clauses.append(dict(id=i, span=text(part["span"]), check=text(part["check"]),
                                     relation=text(part["relation"]), status="pending",
                                     prerequisites=list(range(i)), start=0 if not i else None,
                                     support=[], contradict=[], reference_visit=None))
        # The decomposition may add annotations, but must preserve every original word.
        def words(s):
            return re.findall(r"\w+", s.casefold())
        if not self.clauses or words(original) != words(" ".join(c["span"] for c in self.clauses)):
            raise ValueError("Instruction partition changed the source")
        self.nodes, self.visits, self.boundaries = [], [], []
        self.reviewed = 0
        self.last = None
        self.rejected = []

    def current(self):
        return next((c for c in self.clauses if c["status"] != "confirmed"), self.clauses[-1])

    def snapshot(self):
        return deepcopy(dict(original=self.original, clauses=self.clauses, visits=self.visits,
                             nodes=self.nodes, reviewed=self.reviewed, last=self.last,
                             rejected=self.rejected, boundaries=self.boundaries))

    def context(self, trace, end):
        recent = self.visits[-4:]
        older = self.visits[:-4]
        matches = sorted(older, key=lambda v: trace.similarity(end, v["frame"]), reverse=True)[:2]
        return dict(original=self.original, clauses=self.clauses, active=self.current()["id"],
                    recent_visits=recent, possible_matches=matches, rejected=self.rejected[-3:],
                    last_check=self.last, boundaries=self.boundaries[-4:])

    def frames(self, trace, end, extra=(), sampling="evidence", limit=8):
        if sampling == "uniform":
            return uniform(range(end+1), limit)
        current = self.current()
        turn = next((r["frame"] for r in reversed(trace.rows[:end+1])
                     if r["executed"] in ("left", "right")), None)
        conflict = [f for c in self.clauses for f in c["contradict"]]
        support = [f for c in self.clauses for f in c["support"]]
        anchor = self.nodes[-1] if self.nodes else 0
        priority = [end, current["start"], turn, *sorted(conflict, reverse=True)[:1],
                    *extra, anchor, *sorted(support, reverse=True)[:1],
                    *self.boundaries[-1:], self.reviewed, anchor-1, anchor+1]
        if self.visits:
            best = max(self.visits, key=lambda v: trace.similarity(end, v["frame"]))
            priority.append(best["frame"])
        ids = []
        for i in priority:
            if i is not None and 0 <= i <= end and i not in ids:
                ids.append(i)
        for i in uniform(range(end+1), limit):
            if len(ids) >= limit:
                break
            if all(trace.similarity(i, j) < .985 for j in ids):
                ids.append(i)
        return sorted(ids[:limit])

    def visit(self, frame, reason, info=None, shown=()):
        info = info or {}
        link = info.get("same_as")
        old = self.visits[link] if type(link) is int and 0 <= link < len(self.visits) else None
        refs = evidence(info.get("evidence", []), shown)
        if old and (old["frame"] not in refs or frame not in refs or info.get("matched") is not True):
            old = None
        exits = []
        for edge in info.get("exits", []):
            state = edge["state"]
            if state not in ("seen", "traversed", "blocked"):
                raise ValueError("Invalid exit state")
            if state != "seen" and (len(refs) < 2 or frame not in refs):
                state = "seen"
            exits.append(dict(name=text(edge["name"]), state=state))
        vid = len(self.visits)
        self.visits.append(dict(visit_id=vid, place_id=old["place_id"] if old else vid,
                                parent_visit=vid-1 if vid else None, frame=frame, reason=reason,
                                enter_heading=info.get("heading", "unknown"),
                                landmarks=info.get("landmarks", []), exits=exits,
                                evidence=refs or [frame]))

    def update(self, row, shown, end, reason):
        verdict = row["verdict"]
        if verdict not in ("consistent", "uncertain", "conflict"):
            raise ValueError("Unknown verdict")
        refs = evidence(row["evidence"], shown)
        if not refs:
            raise ValueError("Missing visual evidence")
        place = row.get("visit")
        if place:
            self.visit(end, reason, place, shown)
        for change in row["updates"]:
            idx, status = change["id"], change["status"]
            if type(idx) is not int or not 0 <= idx < len(self.clauses):
                raise ValueError("Unknown clause")
            if status not in ("pending", "tentative", "confirmed", "disputed"):
                raise ValueError("Invalid clause status")
            clause = self.clauses[idx]
            support = evidence(change.get("support", []), shown)
            contra = evidence(change.get("contradict", []), shown)
            if status == "confirmed" and (not support or idx > self.current()["id"]):
                raise ValueError("Unsubstantiated or out-of-order progress")
            if status == "disputed" and not contra:
                raise ValueError("Missing counterevidence")
            if clause["status"] == "confirmed" and status != "confirmed":
                if not contra:
                    raise ValueError("Reopening a clause requires evidence")
                for dep in self.clauses[idx+1:]:
                    dep.update(status="pending", start=None)
            clause["status"] = status
            for key, items in (("support", support), ("contradict", contra)):
                clause[key] = sorted(set(clause[key] + items))
            if self.visits:
                clause["reference_visit"] = self.visits[-1]["visit_id"]
            if status == "confirmed" and idx+1 < len(self.clauses):
                following = self.clauses[idx+1]
                if following["start"] is None:
                    following["start"] = max(support)
        self.reviewed = end
        self.last = dict(verdict=verdict, evidence=refs, fact=text(row["fact"]),
                         goal=row["goal"], frame=end)
        if row["goal"] not in ("supported", "unknown", "contradicted"):
            raise ValueError("Invalid goal evidence")
        if verdict == "conflict":
            self.rejected.append(deepcopy(self.last))
        return self.last
