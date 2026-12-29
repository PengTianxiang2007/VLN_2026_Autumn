"""Record the choice and exact sources before starting the 50 held-out replays."""
import argparse
import json
from replay import HERE,OUT,BASE,base,digest
from paired import load
from score import read,summaries


def freeze(candidate,alternatives):
    v=[candidate]+alternatives+['v11']
    assert len(v)==len(set(v))
    assert not list(OUT.glob("v*/C")) and not list(OUT.glob("v*/rest"))
    groups=['A','B','long']
    report={}
    sources={s.name:digest(s.read_bytes()) for s in
             (BASE,HERE/'replay.py',HERE/'score.py',HERE/'paired.py',HERE/'diagnostic.py',HERE/'rest.py')}
    legacy_hash=None
    keys=None
    for ver in v:
        if ver!='v11':
            src=HERE/(ver+'.py')
            sources[src.name]=digest(src.read_bytes())
        rows=[]
        for g in groups:
            m=read(OUT/ver/g/'manifest.json')
            for k,h in m["sources"].items():
                if h==sources[k]:
                    continue
                # A and B of the v11 baseline predate the additional "long"
                # pool. Check that only the pool selector and CLI differ.
                assert ver=="v11" and g in ("A","B") and k=="replay.py"
                old=(OUT/ver/g/k).read_bytes()
                assert digest(old)==h
                upgraded=old.decode().replace(
                    '    plan=json.loads((HERE/"plan.json").read_bytes())',
                    '    plan_file="long_plan.json" if group=="long" else "plan.json"\n'
                    '    plan=json.loads((HERE/plan_file).read_bytes())').replace(
                        '["A","B","C","stress"]','["A","B","C","stress","long"]')
                assert upgraded.encode()==(HERE/k).read_bytes()
                assert legacy_hash in (None,h)
                legacy_hash=h
            rows.extend(load(g,ver).values())
        assert len(rows)==124
        if keys is None:
            keys={r["key"] for r in rows}
        assert {r["key"] for r in rows}==keys
        report[ver]=summaries(rows)[:2]
    plan=read(HERE/"plan.json")
    final=plan["waves"]["C"]
    held=plan["unobserved_scenes"]
    assert len(held)==10 and set(held)<=set(final["ids"]) and len(final["ids"])==25
    assert not set(final["ids"])&{k.split("-")[1] for k in keys}
    approved=dict(selected_at=base.now(),version=candidate,ablations=alternatives,baseline="v11",
        scope="OpenNav100 offline supervision only, no recovery, no RSI",
        model="Qwen3.8-27B-FP8",served_name=base.MODEL,temperature=0,seed=2,navigation_seed=100,
        development=groups,development_summary=report,early_v11_AB_runner=legacy_hash,validation=dict(group="C",count=50,
        paired_instructions=25,sha256=final["sha256"],scene_subgroup_ids=held),
        supplemental=read(HERE/"rest_plan.json")["waves"]["rest"],
        primary=["failure coverage","success group alert rate","failure alerts before a proposed STOP"],
        secondary=["broad alerts","first alert above 2m","alerts on in-motion samples above 2m","model calls"],
        sources=sources)
    with (HERE/'candidate.json').open('x') as f:
        json.dump(approved,f,indent=2)
    print(candidate,alternatives,approved["selected_at"],sources[candidate+".py"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("candidate")
    p.add_argument("ablations",nargs="*")
    a=p.parse_args()
    freeze(a.candidate,a.ablations)

