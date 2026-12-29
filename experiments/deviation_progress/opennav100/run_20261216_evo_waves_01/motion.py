"""Detect stalled movement from executed commands and tiny RGB thumbnails.

Separate from semantic off-route inference. No simulator state, reference
path, outcome or action from after the decision instant is used.
"""
from collections import deque
from functools import lru_cache
from pathlib import Path
from PIL import Image
import numpy as np

MAX_CHANGE = 255 * 0.01


class ProgressWatch:
    """One watch per episode. A single rotation or bump cannot raise an alarm."""
    def __init__(self):
        self.recent = deque(maxlen=24)
        self.matches = deque(maxlen=10)
        self.position = 0
        self.forwards = 0

    def advance(self, actions, t, read_frame):
        assert self.position <= t
        checked = []
        for i in range(self.position, t):
            if actions[i] != 1:
                continue
            self.forwards += 1
            before, now = read_frame(i), read_frame(i + 1)
            immediate = float(np.abs(now - before).mean())
            # Recurrence across several forward attempts is distinct from
            # returning to the same heading during a scan.
            candidates = [(float(np.abs(now - old).mean()), j)
                          for index, j, old in self.recent if self.forwards - index >= 3]
            diff, last = min([(immediate, i), *candidates])
            self.recent.append((self.forwards, i + 1, now))
            same = diff <= MAX_CHANGE
            self.matches.append(same)
            if same:
                checked.append([i + 1, last, round(diff, 3)])
        self.position = t
        recent = list(self.matches)
        n = sum(recent)
        risk = len(recent) >= 5 and sum(recent[-5:]) >= 4 and recent[-1]
        strict = risk and len(recent) == 10 and n >= 8
        return dict(level=2 if strict else int(risk), recent_count=n, observed=checked)


def thumbnail_reader(capture):
    @lru_cache(maxsize=2)
    def get(t):
        with Image.open(Path(capture) / f"{t:04d}.png") as image:
            return np.asarray(image.convert("RGB").resize((64,48),Image.Resampling.BOX),
                              dtype=np.float32)
    return get


def record(group):
    """Run the monitor separately on a development group's original windows."""
    import json
    from replay import OUT, ROOT, base, digest
    assert group in ("A","B","long","rest")
    raw = (OUT / (group + ".json")).read_bytes()
    parent = OUT / "v31" / group
    assert digest(raw) == json.loads((parent / "manifest.json").read_bytes())["inputs"]
    folder = OUT / "motion" / group
    folder.mkdir(exist_ok=True,parents=True)
    script = Path(__file__).read_bytes()
    snapshot = folder / "motion.py"
    if not snapshot.exists():
        snapshot.write_bytes(script)
    assert snapshot.read_bytes() == script
    for case in json.loads(raw):
        key = case["key"]
        f = folder / (key + ".json")
        if f.exists():
            continue
        windows = json.loads((parent / f.name).read_bytes())["windows"]
        read_frame = thumbnail_reader(ROOT / case["capture"])
        watch = ProgressWatch()
        observed = []
        for w in windows:
            if w["stop"]:
                continue
            t = w["end"]
            check = watch.advance(case["actions"][:t], t, read_frame)
            observed.append(dict(end=t, **check))
        base.write(f, dict(key=key,version=digest(script),checks=observed))
        if any(r["level"] for r in observed):
            print(group,key,[(r["end"],r["level"]) for r in observed if r["level"]][:5],flush=True)
    print("motion complete",group,flush=True)


if __name__ == "__main__":
    import sys
    for group in sys.argv[1:]:
        record(group)

