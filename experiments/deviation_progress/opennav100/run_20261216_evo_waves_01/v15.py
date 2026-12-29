"""Independent rechecks for repeated progress reports and contested STOPs."""
from methods import enum, v11


GOAL = """The robot proposes STOP. You see an ordered approach ending at the
current camera. First quote the FINAL spatial requirement verbatim from the
original navigation text. Judge that exact relation in the LAST frame.
'At a door' means next to the opening, even on the near side. 'Inside' needs
evidence the camera crossed it. 'Just inside' calls for the threshold area.
'By' requires a nearby landmark, not merely one in sight. Compare changes
in scale, floor gap, and door jambs. Distinguish a required landmark from a
similar intermediate one. A side landmark may leave the field of view even
though the robot is next to it. Use reached only with positive local evidence,
short for a clear gap remaining, beyond for continuing past, other for clear
incompatible location. Use uncertain if the view cannot resolve the relation.
Return a short verbatim quote, one visual fact and a verdict in JSON."""


def check_stop(reader,w):
    if not w["stop"]:
        return
    # Re-examine a rejected STOP, or a spatial acceptance at odds with the walk.
    if not w["stop_level"] and (w["endpoint"]["position"]!="arrived" or
                                 w["read"]["stop"] not in ("short","elsewhere")):
        return
    end=w["end"]
    a=reader.case["actions"]
    # Sample by forward steps, not by time spent turning.
    frames=[i for i in range(max(0,end-16),end) if a[i]==1]
    ids=sorted(set([end]+frames[::-2][:3]))
    instruction=reader.case["instruction"]
    data={"original":instruction,"latest":end}
    check=reader.ask("goal_relation",GOAL,data,ids,
        dict(quote={"type":"string"},fact={"type":"string"},
             verdict=enum("reached","short","beyond","other","uncertain")))
    w["relation_check"]=dict(check,views=ids,previous=w["stop_level"])
    quote=check["quote"].strip().strip('."').strip()
    if not quote or quote.casefold() not in instruction.casefold():
        return
    if check["verdict"]=="reached":
        w["stop_level"]=0
    elif check["verdict"]=="uncertain":
        w["stop_level"]=min(w["stop_level"],1)
    elif w["stop_level"]==0:
        # A dissenting last-frame audit still matters. Flag uncertainty only.
        w["stop_level"]=1

TREND = """Check an ordered walk for a missed turn, changed branch or overshoot,
using actual changes between the labelled views. The original destination may be
a threshold, a region, or a particular object. Describe the most relevant visible
reference early and where it is now, including what replaced it in front.
A passed goal requires a previously NEAR required stopping landmark followed by
travel beyond or away from it. A missed branch requires seeing the required
opening or turning point and moving past it on a different path. A diversion
requires entering an incompatible area or going back over a completed segment.
Normal turns to face a path, walking around obstacles, temporary occlusion, and
approaching an upcoming landmark are compatible. Do not invent missing objects.
If you cannot establish the earlier and later facts use unclear. Strong evidence
needs incompatible motion visible in the images, not a possible future error.
F is a forward command, L/R are turns. Keep the evidence short. JSON only."""


def check_path(reader,w,history,last):
    a=reader.case["actions"]
    end=w["end"]
    if w["stop"] or len(history)<2 or w["route_level"]==2:
        return last
    same=w["read"]["observed"]==history[-1]["read"]["observed"]
    raw=w["initial"] and a[w["start"]:end].count(1)>=3
    if not ("audit" in w or same or raw):
        return last
    if last>=0 and a[last:end].count(1)<6:
        return last
    start=history[-3:][0]["start"]
    forward=[i+1 for i in range(start,end) if a[i]==1]
    if len(forward)<8:
        return last
    refs=[start,history[-2]["end"],history[-1]["end"],end]
    refs.extend(forward[round(j*(len(forward)-1)/5)] for j in range(1,5))
    ids=sorted(set(refs))
    data=dict(original=reader.case["instruction"],start=start,current=end,
              executed="".join("SFLR"[i] for i in a[start:end]))
    answer=reader.ask("trend",TREND,data,ids,
        dict(earlier={"type":"string"},now={"type":"string"},
             change=enum("compatible","unclear","missed_branch","diversion","passed_goal"),
             strength=enum("weak","strong")))
    w["path_check"]=dict(answer,previous=w["route_level"],views=ids)
    if answer["change"] not in {"compatible","unclear"}:
        level=2 if answer["strength"]=="strong" else 1
        w["route_level"]=max(w["route_level"],level)
    return end


def run(reader):
    history=[]
    last=-1
    for w in v11(reader):
        check_stop(reader,w)
        last=check_path(reader,w,history,last)
        history.append(w)
        yield w

