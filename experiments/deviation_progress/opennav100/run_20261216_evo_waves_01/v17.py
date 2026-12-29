"""Use named visual evidence for progress, and separately review the last approach."""
from methods import enum, v11
import re


def order_check(text,actions):
    # Only explicit turn imperatives. Leave out descriptions of an object being
    # on one side, and soft bearings such as "slightly left".
    signs=re.findall(r"\b(?:(?:turn|take|make|go)\s+(?:(?:a|to the|to your|another)\s+)?|"
                     r"immediately\s+)(left|right)\b",text.casefold())
    if not signs:
        return None
    # A single adjustment may only be centering the view. For a required turn,
    # look for two matching commands close together with no counter-turn in between.
    found=[]
    j=0
    for sign in signs:
        token=2 if sign=="left" else 3
        candidate=None
        while j<len(actions):
            a=actions[j]
            j+=1
            if a==token:
                if candidate is not None and j-candidate<=4:
                    found.append([sign,candidate-1,j])
                    while j<len(actions) and actions[j]==token:
                        j+=1
                    break
                candidate=j
            elif a in (2,3):
                candidate=None
        else:
            return dict(ordered=signs,matched=found,missing=sign)
    return None

ORDER = """Use the actual turn sequence with the views. A simple motion parser
could not find a large turn mentioned in the instruction. Small corrections,
curved routes and imperfect parsing are possible. Does the camera enter a
different branch or continue straight beyond the indicated turn? Choose conflict
only with direct positive evidence such as a bypassed side opening and movement
into a competing room. An unidentified landmark alone is inconclusive. Describe
the visual event before making this decision."""

def check_order(reader,w):
    if not w["stop"]:
        return
    a=reader.case["actions"][:w["end"]]
    gap=order_check(reader.case["instruction"],a)
    if not gap:
        return
    end=w["end"]
    ids=sorted(set([round(end*i/7) for i in range(8)]))
    data=dict(instruction=reader.case["instruction"],executed="".join("SFLR"[i] for i in a),
              legend="F forward, L/R turn left/right",parser=gap)
    x=reader.ask("turn_order",ORDER,data,ids,
                 dict(event={"type":"string"},motion=enum("compatible","inconclusive","conflict")))
    w["order_check"]=dict(**x,parser=gap,views=ids,previous=w["route_level"])
    if x["motion"]=="conflict":
        w["route_level"]=max(w["route_level"],2 if w["endpoint"]["position"]=="wrong_place" else 1)

NEAR = """Review a proposed STOP from the last approach. Identify the final destination
and its required spatial relation. Describe what remains between the camera and
that place now. Judge proximity with ordinary indoor navigation tolerance.
A doorway or entrance can be reached from just outside. For entering a room,
look for crossing, a foreground door frame or being inside. A small gap or an
object immediately to one side can be close enough. 'near' requires a distinctive
matching feature beside or immediately around the camera. 'far' requires a
substantial stretch of floor, a different space still to traverse or evidence of
having walked well past. 'different' is a positive mismatch of location or object.
Do not count an unrelated object of similar appearance as the goal. Choose
'uncertain' when proximity cannot be resolved from these images. JSON only."""


def check_stop(reader,w):
    if not w["stop"] or not w["stop_level"]:
        return
    if w["endpoint"]["position"]=="wrong_place" or w.get("proximity",{}).get("location")=="other":
        # Recognising a nearby object cannot resolve a contradictory place.
        return
    t=w["end"]
    a=reader.case["actions"]
    steps=[i for i in range(max(0,t-20),t) if a[i]==1]
    ids=sorted(set([t]+steps[::-3][:3]))
    data=dict(instruction=reader.case["instruction"],current=t)
    x=reader.ask("local_area",NEAR,data,ids,
        dict(goal={"type":"string"},separation={"type":"string"},
             proximity=enum("near","far","different","uncertain")))
    w["local_check"]=dict(**x,previous=w["stop_level"],views=ids)
    if x["proximity"]=="near":
        w["stop_level"]=1 if w["initial"]==2 else 0
    elif x["proximity"]=="uncertain":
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
    return end



# Require explicit evidence concerning the required stopping landmark. The
# five-way trend classification is recorded for diagnosis only.
def nouns(text):
    return {x.rstrip('s') for x in re.findall("[a-z]+",text.lower()) if len(x)>3} - set(
        "room area place turn left right walk straight continue hallway door doorway "
        "stop wait enter front from through past near next into toward when then "
        "until before after beyond your there across down reach away side this with "
        "first last that along stand behind ground where back".split())


def evidence(reader,w):
    check=w.get("path_check")
    if not check:
        return
    w["route_level"]=check["previous"]
    goal=re.split(r"\b(?:stop|wait|stand)\b",reader.case["instruction"],flags=re.I)[-1]
    current=check["now"]
    old=check["earlier"]
    shared=nouns(goal)&nouns(current)&nouns(old)
    moving=bool(re.search(r"\b(behind|away from|past|beyond|passed)\b",current,re.I))
    w["evidence"]=dict(shared=sorted(shared),moving=moving)
    if shared and moving:
        # Mild lateral offsets are not a confirmed departure.
        hedged=bool(re.search(r"\b(slightly|partly|possibly|maybe|seems|appears)\b",current,re.I))
        w["route_level"]=max(w["route_level"],1 if hedged else 2)


def run(reader):
    history=[]
    last=-1
    for w in v11(reader):
        last=check_path(reader,w,history,last)
        evidence(reader,w)
        check_stop(reader,w)
        check_order(reader,w)
        history.append(w)
        yield w

