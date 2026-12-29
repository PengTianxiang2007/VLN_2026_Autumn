"""Supervision only. Keep the route and final proximity checks distinct."""
from hashlib import sha256
from pathlib import Path
from v37 import run as observe
from v36 import review_gap

for module, digest in (
    ("v36.py","197be9681debbb856b5e2f6c13096fa7fd32f30ec5de0363226a0917191b1b9d"),
    ("v37.py","8dcbeeb52dddd81afb9d893b2ad84480680de94e8a4490e55f5216edbb7ec835"),
):
    assert sha256(Path(__file__).with_name(module).read_bytes()).hexdigest() == digest


def run(reader):
    prior_route_alarm = False
    for w in observe(reader):
        # Proximity alone cannot resolve a dispute about room identity.
        if (w["stop"] and not prior_route_alarm
                and w["endpoint"]["position"] == "outside"):
            review_gap(reader, w)
        prior_route_alarm |= w["route_level"] >= 2
        yield w
