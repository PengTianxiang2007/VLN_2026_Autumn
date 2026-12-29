"""The original 50 paired cases. Read no supervisor outputs or labels."""
from lock import check, VERSION
from reserve import read,sha,HERE,PREV,OUT
import replay


if __name__ == "__main__":
    lock = check()
    hold = read(HERE/"reserved.json")
    data = (PREV/"C.json").read_bytes()
    assert sha(data) == hold["c_digest"]
    cases = read(PREV/"C.json")
    assert len(cases)==50
    assert {c["key"] for c in cases} == {b+"-"+r for b in ("asena","streamvln") for r in hold["c_ids"]}
    assert all(set(c)=={"actions","instruction","capture","key"} for c in cases)
    if not (OUT/"C.json").exists():
        (OUT/"C.json").write_bytes(data)
    assert (OUT/"C.json").read_bytes() == data
    (OUT/"ports.json").write_bytes((PREV/"ports.json").read_bytes())
    replay.OUT = OUT
    replay.run("C",VERSION,[],lock["clients_per_card"])

