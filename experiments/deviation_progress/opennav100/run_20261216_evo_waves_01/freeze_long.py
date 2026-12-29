"""Hold out the scene overlap from the pre-existing long trajectory pool."""
import json
from datetime import datetime,timezone
from pathlib import Path
from freeze import HERE, OUT, digest


def main():
    plan=json.loads((HERE/"plan.json").read_text())
    payload=(OUT/"stress.json").read_bytes()
    assert digest(payload)==plan["waves"]["stress"]["sha256"]
    pool=json.loads(payload)
    keep=[x for x in pool if Path(x["capture"]).parts[-3] in plan["prior_scenes"]]
    keys=[x["key"] for x in keep]
    removed=[x["key"] for x in pool if x["key"] not in keys]
    ids={k.split("-")[-1] for k in keys}
    assert len(keep)==2*len(ids)==44 and len(removed)==2
    assert not ids.intersection(plan["waves"]["C"]["ids"])
    blob=json.dumps(keep,indent=1).encode()
    obj=dict(created=datetime.now(timezone.utc).isoformat(),source="stress",excluded=removed,
             reason="Reserve all scenes absent from the pilot for C. Previously attempted routes only.",
             waves=dict(long=dict(ids=sorted(ids),sha256=digest(blob),n=len(keep),
                                  steps=sum(len(r["actions"]) for r in keep))))
    with (HERE/"long_plan.json").open("x") as f:
        json.dump(obj,f,indent=2)
    with (OUT/"long.json").open("xb") as f:
        f.write(blob)
    print(obj["waves"]["long"])


if __name__=="__main__":
    main()

