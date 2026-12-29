"""A distance-only STOP challenge must distinguish a wrong room from a small gap."""
from hashlib import sha256
from pathlib import Path
from methods import enum
from v35 import run as observe

assert sha256(Path(__file__).with_name("v35.py").read_bytes()).hexdigest() == (
    "6df85956ea449d5a708f0ebb2dd96ad888ea529d84366ee55368a30da5c46ecf")


NEIGHBORHOOD = """Review the last approach to a proposed indoor stopping point.
The images are chronological first-person views. The task allows normal stopping
tolerance up to about three metres of walkable distance. A forward command F is
at most 0.25 m and can be blocked. L and R turn 15 degrees. Use apparent size
change, floor space, furniture and door frames for scale. Compare the remaining
approach to the camera's recent visible translation. An object filling one edge
or just behind may be close. A distinct required room beyond another room, a wall
in the way, or a target still across a large room is different. Do not turn
absence into a positive mismatch. An approach to the wrong object of a repeated
type is not arrival. Judge distance to a walkable location consistent with the
final requirement, not distance to the centre of a piece of furniture.
Return JSON: goal is a short verbatim quote of the last requirement, cue is one
visible fact about the intervening space. assessment is "nearby" if evidence
places this camera within a few ordinary steps of the correct stopping area,
"substantial" if it would still take more than the tolerance to approach,
"incompatible" for a positively identified different location or approach, or
"uncertain" when the remaining walk is ambiguous. Keep each answer concise."""


def review_gap(reader,w):
    if not w["stop"] or w["stop_level"] != 2 or w["route_level"] or w["initial"]:
        return
    if w.get("final_review",{}).get("judgment") == "wrong":
        return
    if w.get("proximity",{}).get("location") == "other":
        return
    if w.get("spatial",{}).get("result") in ("relation","bypassed"):
        return
    t = w["end"]
    a = reader.case["actions"][:t]
    forward = [i for i,v in enumerate(a) if v == 1]
    views = sorted({t, *[forward[-j] for j in (1,3,6,9,12,16) if j<=len(forward)]})
    s = views[0]
    text = reader.case["instruction"]
    answer = reader.ask("neighborhood", NEIGHBORHOOD,
        dict(instruction=text, start=s, current=t, executed="".join("SFLR"[v] for v in a[s:])), views,
        dict(goal={"type":"string"}, cue={"type":"string"},
             assessment=enum("nearby","substantial","incompatible","uncertain")))
    w["neighborhood"] = dict(answer,previous=w["stop_level"],views=views)
    span = answer["goal"].casefold().strip(' ."')
    if not span or span not in text.casefold():
        return
    if answer["assessment"] == "nearby":
        w["stop_level"] = 1


def run(reader):
    earlier = False
    for w in observe(reader):
        if not earlier:
            review_gap(reader,w)
        earlier = earlier or w["route_level"] >= 2
        yield w
