"""Supplementary asynchronous replay of two existing Qwen observation streams.

No access to success labels or reference locations here. The previous monitor's
last recognized node can be behind its actual return; it cannot fire retroactively.
"""
import argparse
import json
import re
from pathlib import Path
from replay import HERE,OUT,base,digest


def read(p):
    return json.loads(p.read_bytes())


def normalize(text):
    return re.findall("[a-z0-9]+",text.casefold())


def prior_observations(key):
    model,num=key.split("-")
    prev=OUT.parent/("run_20261213_"+model+"_replay_01")/num
    # The supervisor output locator is used only to open the event stream.
    attempt=read(prev/"done.json")["attempt"]
    p=prev/attempt/"qwen_supervision"/"events.jsonl"
    records=[]
    calls=0
    for s in p.read_text().splitlines():
        if not s.strip():
            continue
        x=json.loads(s)
        if x['kind'] not in ("selection","dedup","verdict"):
            continue
        assert x["raw_response"]["model"]==base.MODEL
        calls+=1+int(x.get("retries",0))
        if x["kind"]=="verdict":
            assert x["A"]<=x["B"]<=x["window_end"]<=x["robot_frame"]
            records.append({key:x[key] for key in ("A","B","window_end","robot_frame",
                                      "progress_at_A","committed_progress","deviated")})
    assert all(a["robot_frame"]<=b["robot_frame"] for a,b in zip(records,records[1:]))
    return records,calls


class PrefixCheck:
    """Check a second reader's chronological progress before acting on a warning."""
    def __init__(self,instruction):
        self.instruction=normalize(instruction)
        self.prefix=[]
        self.advances=0

    def accept(self,event):
        progress=normalize(event["committed_progress"])
        if self.instruction[:len(progress)]!=progress:
            return
        if len(self.prefix)<len(progress) and progress[:len(self.prefix)]==self.prefix:
            self.advances+=1
            self.prefix=progress

    def test(self,event,actions):
        t=len(actions)
        assert event["robot_frame"]<=t
        if not event["deviated"]:
            self.accept(event)
            return None
        a,b=event["A"],event["B"]
        old=normalize(event["progress_at_A"])
        inside=bool(old) and old==self.prefix and len(old)<len(self.instruction)
        traveled=actions[a:b].count(1)
        later=actions[b:t]
        turn=bool(re.search("[LR]{3,}","".join("SFLR"[i] for i in later)))
        level=0
        if inside and traveled>=3:
            level=1
            if self.advances>=2 and later.count(1)>=3 and not turn:
                level=2
        return dict(observed_at=event["window_end"],node=b,returned_at=event["robot_frame"],effective_at=t,
                    progress_updates=self.advances,unfinished=inside,prior_forward=traveled,
                    later_forward=later.count(1),turned_again=turn,level=level)


def merge(case,primary,events):
    ptr=0
    verifier=PrefixCheck(case["instruction"])
    actions=case["actions"]
    windows=[]
    for w in primary:
        t=w["end"]
        # Check the current view and commands at the first regular window
        # on or after return. Do not manufacture a frame or a STOP proposal.
        while not w["stop"] and ptr<len(events) and events[ptr]["robot_frame"]<=t:
            ev=events[ptr]
            ptr+=1
            check=verifier.test(ev,actions[:t])
            if check is None:
                continue
            w=dict(w,secondary=check,prior_route=w["route_level"],
                   route_level=max(w["route_level"],check["level"]))
        windows.append(w)
    return windows


def run(group):
    cases=read(OUT/(group+".json"))
    dest=OUT/"v32"/group
    source=OUT/"v31"/group
    original=read(source/"manifest.json")
    assert original["inputs"]==digest((OUT/(group+".json")).read_bytes())
    raw=Path(__file__).read_bytes()
    dest.mkdir(parents=True,exist_ok=True)
    config=dict(version="v32",group=group,inputs=original["inputs"],model=base.MODEL,
                primary_sources=original["sources"],second="December 13 historical Qwen monitor",
                sources={"fusion.py":digest(raw)},keys=[c["key"] for c in cases])
    if not (dest/"manifest.json").exists():
        base.write(dest/"manifest.json",dict(config,started=base.now()))
        (dest/"fusion.py").write_bytes(raw)
    else:
        mf=read(dest/"manifest.json")
        assert all(mf[k]==v for k,v in config.items())
    for case in cases:
        key=case["key"]
        path=dest/(key+".json")
        if path.exists():
            continue
        initial=read(source/path.name)
        events,added=prior_observations(key)
        windows=merge(case,initial["windows"],events)
        total=initial["calls"]+added
        record=dict(key=key,group=group,version="v32",elapsed=0,windows=windows,calls=total,cached=total,
                    secondary_calls=added,primary_calls=initial["calls"],ended=base.now())
        for label,threshold in (("strict",2),("broad",1)):
            record[label]=next((w["end"] for w in windows if max(w["route_level"],w["stop_level"])>=threshold),None)
        base.write(path,record)
    print(group,"merged",len(cases))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("group")
    run(ap.parse_args().group)

