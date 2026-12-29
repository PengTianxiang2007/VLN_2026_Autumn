"""While walking, the final waiting instruction cannot identify a wrong branch."""
from hashlib import sha256
from pathlib import Path
import re
from v35 import run as observe

assert sha256(Path(__file__).with_name("v35.py").read_bytes()).hexdigest() == (
    "6df85956ea449d5a708f0ebb2dd96ad888ea529d84366ee55368a30da5c46ecf")


def route_evidence(recent, text):
    for q in recent:
        if not q or q["kind"] == "none":
            continue
        span = q["clause"].strip(' ."').casefold()
        fact = q["issue"].strip(" .").casefold()
        if not span or span not in text.casefold() or fact in ("", "none", "unknown"):
            continue
        # Failure to see or stop at a final object is ambiguous until STOP.
        # A previously established overshoot is still a movement event.
        if q["kind"] != "passed" and re.match(
                r"^(?:and |then )*(?:wait|stand|stop|pause|halt)\b", span):
            continue
        return True
    return False


def run(reader):
    recent = []
    for w in observe(reader):
        recent = (recent + [w.get("hypothesis")])[-3:]
        s = w.get("segment", {})
        if (s.get("repeated") and s["previous_route"] < 2 and w["route_level"] == 2
                and s["primary"] < 2 and not route_evidence(recent,reader.case["instruction"])):
            w["only_waiting_clause"] = True
            w["route_level"] = 1
        yield w
