"""Selective place verification with delayed review of ordered branch requirements."""
from methods import enum, v4, terms, repeated, occupation, target_room, DISTANCE
import re




def monitor(reader):
    """Keep the v11 action cadence, select place calls with current evidence."""
    recent=[]
    last_check=None
    actions=reader.case["actions"]
    for w in v4(reader):
        t=w["end"]
        words=terms(w["read"]["next_requirement"])
        related=[i for i,old,risk in recent if repeated(words,old)]
        if len(related)>=2 and not w["stop"] and w["route_level"]<2:
            first=related[0]
            moves=actions[first:t]
            if (moves.count(1)>=8 and moves.count(2)+moves.count(3)>=2
                    and (last_check is None or actions[last_check:t].count(1)>=8)):
                # Preserve the movement check even when a room classifier
                # would have little reason to distinguish interior types.
                w["room_slot"]=first
                last_check=t
                crossing=re.search(r"\b(?:entered|crossed|stepped into|inside|"
                    r"(?:walk\w*|mov\w*|turn\w*|pass\w*) (?:forward )?into)\b",w["read"]["observed"],re.I)
                if crossing or w["initial"] or any(h[2] for h in recent[-2:]):
                    level,audit=occupation(reader,first,t)
                    w["audit"]=audit
                    cmp=audit.get("comparison")
                    if cmp and cmp["relation"]=="different_room":
                        goal=target_room(reader)
                        w["target_room"]=goal
                        name=goal["span"].casefold().strip()
                        explicit=(goal["kind"]=="named_room" and name
                            and name in reader.case["instruction"].casefold()
                            and name==cmp["destination"].casefold().strip())
                        level=2 if explicit else 1
                    w["route_level"]=max(w["route_level"],level)
        recent.append((t,words,w["initial"]))
        recent=recent[-4:]
        if w["stop"] and w["endpoint"]["position"] in ("outside","wrong_place"):
            check=reader.ask("proximity",DISTANCE,dict(instruction=reader.case["instruction"]),[t],
                dict(landmark={"type":"string"},evidence={"type":"string"},
                     location=enum("here","ahead","other","unclear")))
            w["proximity"]=check
            if check["location"]=="here":
                w["stop_level"]=0
            elif check["location"]=="unclear":
                w["stop_level"]=1
        yield w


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
    if not ("room_slot" in w or same or raw):
        return last
    if last>=0 and a[last:end].count(1)<6:
        return last
    start=history[-3:][0]["start"]
    forward=[i+1 for i in range(start,end) if a[i]==1]
    if len(forward)<8:
        return last
    focus=goal_words(reader.case["instruction"])
    mentioned=nouns(" ".join(q["read"]["observed"] for q in history[-3:]+[w]))
    if not focus or (not focus & mentioned and not same):
        # Preserve the schedule of opportunities, including skipped slots.
        w["skipped_trend"]="no grounded target in recent observations"
        return end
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
    return {x.rstrip('s') for x in re.findall("[a-z]+",text.lower()) if len(x)>=3} - set(
        "room area place turn left right walk straight continue hallway door doorway "
        "stop wait enter front from through past near next into toward when then "
        "until before after beyond your there across down reach away side this with "
        "first last that along stand behind ground where back the and you out its "
        "for all any one two are has was get can but off not end".split())


def after_wait(text):
    """A wait can be followed by an explicit further movement."""
    cues=re.split(r"\b(?:stop|stand|wait)\b",text,flags=re.I)
    if len(cues)<2:
        return ""
    later=re.split(r"\bthen\s+(?=(?:turn|walk|go|continue|enter|exit|take|make|leave)\b)",cues[-1],flags=re.I)
    return later[-1].strip(" .") if len(later)>1 else ""


def goal_words(instruction):
    clauses=re.split(r"\b(?:stop|wait|stand)\b",instruction,flags=re.I)
    # Avoid reusing an intermediate landmark when the last clause just says STOP.
    tail=clauses[-1].strip(" .")
    if len(clauses)==1:
        tail=re.split(r"[.!?]|,\s*then\s+|\b(?:and|to)\s+(?:enter|reach|approach)\b",tail,flags=re.I)[-1]
    return nouns(after_wait(instruction) or tail)-{"hall","corridor","passage","another","other"}


def passed_reference(current,shared):
    """Tie passage to a landmark within a clause, not across the whole report."""
    for part in re.split(r"[.,;]|\b(?:and|but|while|then)\b",current.lower()):
        if re.search(r"\b(?:not|without|before)\b",part):
            continue
        if "behind" in part and shared & nouns(part.split("behind")[0]):
            return True
        m=re.search(r"\b(?:away from|past|beyond|passed)\b(.+)",part)
        if m:
            obj=m.group(1)
            if re.search(r"^\s*(it|them)\b",obj) and shared:
                return True
            if not re.search(r"^\s*through\b",obj) and shared & nouns(obj):
                return True
    return False


def confirm_motion(reader,w,history):
    if not w["initial"] or w["stop"]:
        return
    a=reader.case["actions"][w["start"]:w["end"]]
    segment="".join("SFLR"[x] for x in a)
    changes=list(re.finditer(r"[LR]{3,}",segment))
    recent=segment[changes[-1].end():] if changes else segment
    if changes and recent.count("F")<3 and (w["route_level"]==1 or (history and "pending_turn" in history[-1])) and "target_room" not in w:
        # Keep this evidence for the next interval without interrupting a scan.
        w["pending_turn"]=w["route_level"]
        w["route_level"]=0
        return
    if not history or w["route_level"]==2:
        return
    p=history[-1]
    if (p["initial"]==w["initial"]==1 and "pending_turn" not in p
            and p["read"]["observed"]!=w["read"]["observed"]
            and reader.case["actions"][p["start"]:p["end"]].count(1)>=3
            and a.count(1)>=3 and any(q.get("audit",{}).get("blind",{}).get("entered")=="yes"
                                     for q in (p,w))):
        w["confirmed_entry"]=p["end"]
        w["route_level"]=2


VISIBLE = """Describe only what is visible in the single current image.
Locate the final landmark indicated by the supplied words and original text.
Choose ahead if it is visible in front of the camera, alongside if any part
of the landmark is immediately next to the camera or along either edge,
absent if the image clearly shows other objects and no matching landmark,
unclear if identity is ambiguous. Do not infer motion. Output JSON with two keys: "fact" (a visual
description of what you see in at most 15 words) and "where" (one of
"ahead", "alongside", "absent", "unclear")."""


def evidence(reader,w):
    check=w.get("path_check")
    if not check:
        return
    current=check["now"]
    old=check["earlier"]
    shared=goal_words(reader.case["instruction"])&nouns(current)&nouns(old)
    moving=passed_reference(current,shared)
    w["evidence"]=dict(shared=sorted(shared),moving=moving)
    if shared and moving:
        last=reader.ask("visible_now",VISIBLE,dict(landmark_words=sorted(shared),
            instruction=reader.case["instruction"]),[w["end"]],
            dict(fact={"type":"string"},where=enum("ahead","alongside","absent","unclear")))
        w["departure_check"]=last
        if last["where"] in ("ahead","alongside"):
            return
        # Mild lateral offsets are not a confirmed departure.
        hedged=bool(re.search(r"\b(slightly|partly|possibly|maybe|seems|appears)\b",current,re.I))
        w["route_level"]=max(w["route_level"],1 if hedged or last["where"]=="unclear" else 2)



RECHECK = """These forward-facing views start near a proposed waiting point and
continue to the current position. Read the original instruction. Was the FINAL
stopping location already reached in the earlier views? Did subsequent forward
motion take the camera past that location?
Output JSON with keys anchor (name one visual fact in the first views), current
(name one different visible fact at the end), outcome. Use "continued" if still
on a required approach, "within" for small adjustments around a goal, "overrun"
only with positive evidence of leaving a reached goal or walking well beyond the
required point of entry, "unclear" otherwise. Do not treat passing an intermediate
landmark or initial alignment as a missed stop. Keep both facts under 18 words."""


def check_wait(reader,w,history):
    # Look for continued travel after the primary reader has repeatedly said
    # that the immediate requirement is to wait and described apparent arrival.
    r=w["read"]
    if after_wait(reader.case["instruction"]):
        return
    if not re.match(r"^(?:wait|stop|stand|stay)\b",r["next_requirement"],re.I):
        reader.wait_anchor=None
        return
    a=reader.case["actions"]
    end=w["end"]
    anchor=getattr(reader,"wait_anchor",None)
    if anchor is None:
        if re.search(r"\b(inside|next to|directly (?:in front|beside|at)|positioned (?:at|by|near|in)|"
                     r"beside|entered|reached|at the (?:entrance|threshold|door|base))\b",r["observed"],re.I):
            reader.wait_anchor=end
        return
    if (not w["stop"] and anchor==-1 and history
            and history[-1].get("wait_review",{}).get("outcome")=="within"
            and history[-1]["read"]["next_requirement"]==r["next_requirement"]
            and a[w["start"]:end].count(1)>=5):
        # A second forward interval after a checked arrival calls for attention.
        # No automatic promotion to strict, since the room itself may be large.
        w["continued_after_wait"]=history[-1]["end"]
        w["route_level"]=max(1,w["route_level"])
    if w["stop"] or anchor<0 or a[anchor:end].count(1)<10:
        return
    reader.wait_anchor=-1
    ids=sorted(set([max(0,anchor-3),anchor,(anchor+end)//2,max(anchor,end-3),end]))
    x=reader.ask("wait_review",RECHECK,dict(original=reader.case["instruction"],
                 earlier=anchor,current=end),ids,dict(anchor={"type":"string"},current={"type":"string"},
                 outcome=enum("continued","within","overrun","unclear")))
    w["wait_review"]=dict(**x,views=ids,previous=w["route_level"])
    # Independent evidence of having passed the goal is required for a firm alert.
    if x["outcome"]=="overrun":
        w["route_level"]=2
    elif x["outcome"]=="unclear":
        w["route_level"]=max(1,w["route_level"])


FINAL = """Judge an indoor robot's planned STOP after a walk. Use the views in
chronological order. Identify the final instruction segment and the room, object
or boundary it actually refers to. Do not replace it with an intermediate cue.
Return JSON with three keys. "required" is the final instruction verbatim.
"seen" is a short sentence describing the camera's actual spatial relation to it.
"judgment" is one of:
"local" = the camera is in the required immediate vicinity, even when a nearby
object has just slipped off-screen, or reaching a doorway from the near side.
"unfinished" = direct visual evidence of a substantial remaining approach,
a different required room still to enter, or an opening clearly bypassed.
"wrong" = a different location supported by visible incompatible features.
"unknown" = uncertain identity, a possible small offset, or missing evidence.
Think about where the camera is, not only what is visible. For a direction or
ordered sequence check whether the observed approach fits. Use unknown when the
exact target cannot be distinguished. Do not infer error simply from absence."""


def check_goal(reader,w,history):
    if not w["stop"] or w["route_level"]>=2:
        return
    t=w["end"]
    endpoint=w["endpoint"]["position"]
    near=w.get("proximity",{}).get("location")
    initial=w["stop_level"]
    # Review disagreements both ways. A single endpoint reading must not
    # silently override contradictory evidence about which room it is.
    contested=(initial>0 or endpoint=="wrong_place" or
               (endpoint=="outside" and near in ("unclear","here")) or
               (endpoint=="arrived" and w["read"]["stop"] in ("short","elsewhere")))
    if not contested:
        return
    prior=history[-2:]
    ids=sorted(set([p["end"] for p in prior]+[w["start"],(w["start"]+t)//2,t]))
    x=reader.ask("final_review",FINAL,dict(original=reader.case["instruction"],final=t),ids,
            dict(required={"type":"string"},seen={"type":"string"},
                 judgment=enum("local","unfinished","wrong","unknown")))
    w["final_review"]=dict(**x,views=ids,previous=initial)
    outcome=x["judgment"]
    phrase=x["required"].strip(' ."')
    if not phrase or phrase.casefold() not in reader.case["instruction"].casefold():
        return
    if outcome=="local":
        # An arrival near a different object, or entry into an unnamed room,
        # does not invalidate an independently established mismatch.
        grounded=goal_words(phrase)&nouns(x["seen"])
        if near=="other" or (endpoint=="wrong_place" and not grounded):
            return
        if initial==2:
            w["stop_level"]=1
        elif initial==1 and not w["initial"]:
            w["stop_level"]=0
    elif outcome in ("wrong","unfinished"):
        if endpoint in ("outside","wrong_place") and near!="here":
            w["stop_level"]=2
        elif endpoint=="arrived" and ((outcome=="unfinished" and w["read"]["stop"]=="short")
                                     or (outcome=="wrong" and w["read"]["stop"]=="elsewhere")):
            w["stop_level"]=2
        elif outcome=="wrong" and endpoint=="wrong_place":
            w["stop_level"]=2
        else:
            w["stop_level"]=max(initial,1)
    elif initial==2 and endpoint=="outside" and not w["initial"]:
        w["stop_level"]=1
    elif initial==0 and near=="unclear":
        w["stop_level"]=1
    if initial==0 and endpoint=="outside" and near=="unclear":
        w["stop_level"]=max(1,w["stop_level"])




BOUNDARY = """Inspect the nearest surfaces on both sides of this forward
camera. Describe what intersects the left edge and right edge in the FINAL
image. Look for thick near jambs, the inside edges of door leaves, a sharp
floor transition, a sill or an overhead lintel. Has the camera actually
reached an opening? A different opening of the next room might be visible in
the distance. A picture frame or trim on furniture is not a doorway.
Do not assume the camera is following any particular route. Return JSON:
"left" and "right" are short descriptions of visible surfaces at the two
edges; "crossing" is one of "straddling" (strong visual evidence of the
camera being at an opening), "approaching" (a floor gap still separates
the camera and the nearest opening), "none" or "uncertain"."""


def boundary(reader,w):
    # A doorway seen at the far end need not be the one in the instruction.
    # Allow uncertainty about the instance, never infer completion from a jamb.
    if (not w["stop"] or w["stop_level"]!=2 or w["route_level"]>=2
            or w.get("proximity",{}).get("location")!="ahead"):
        return
    text=reader.case["instruction"]
    last=re.split(r"\b(?:stop|wait|stand)\b",text,flags=re.I)[-1].strip()
    if not re.search(r"\b(?:doors?|doorways?|entrance|threshold|exit|archway|opening)\b",last,re.I):
        return
    a=reader.case["actions"]
    t=w["end"]
    before=[i for i in range(max(0,t-15),t) if a[i]==1]
    ids=sorted(set(([before[-3:][0]] if before else [])+[t]))
    x=reader.ask("boundary",BOUNDARY,dict(current=t),ids,
        dict(left={"type":"string"},right={"type":"string"},
             crossing=enum("straddling","approaching","none","uncertain")))
    w["boundary"]=dict(x,previous=w["stop_level"],views=ids)
    if x["crossing"]=="straddling":
        w["stop_level"]=1


SPATIAL = """A robot is proposing to stop now. Decide whether it fulfilled the
last spatial requirement in the navigation instruction. If the instruction says
to stop and THEN do something else, the later requirement is the final one.
Use the sequence of views. A view of a door is not necessarily a crossing,
and being at one doorway does not establish which doorway it is. Compare a
required preceding landmark or side with the observed approach. Check the
physical relation: approaching vs turning at an object, beside vs beyond it,
between two things vs inside one, the requested instance vs a different one.
F=forward command, L/R=turn. Small steering adjustments can add up. The path
may differ in detail. Do not assume an unseen object is absent or a missing
frame means a missed room. Allow normal tolerance around an entrance.
Return a JSON object with these keys. "requirement" is a short exact quote
from the final instruction; "approach" is one concrete fact about the preceding
views; "current" is the exact current place and relation supported by the
last one or two views. "result" must be one of:
"met" for a matching approach and endpoint with visible support,
"unfinished" for clear evidence of a remaining turn or approach,
"bypassed" for passing the required location or going into a different area,
"relation" for a visibly conflicting side, object, order or physical relation,
"unclear" where there is no such evidence. Do not infer identity from proximity.
Keep each answer concise."""


def tail_requirement(text):
    text=text.strip(" .")
    pieces=re.split(r"\b(?:stop|stand|wait)\b",text,flags=re.I)
    if len(pieces)>1:
        return pieces[-1].strip(" .")
    return re.split(r"\.\s+|\bthen\s+",text,flags=re.I)[-1]


def spatial(reader,w):
    if not w["stop"] or w["route_level"]>=2:
        return
    text=reader.case["instruction"]
    tail=tail_requirement(text)
    threshold=w.get("boundary",{}).get("crossing")=="straddling"
    relation=bool(re.search(
        r"\b(?:between|first|second|third|last|enter|turn|(?:make|take) (?:a )?(?:right|left)|"
        r"in front of|before|after|beside|across from|through|right of|left of|next to)\b",tail,re.I))
    if not (threshold or (relation and (w["stop_level"]<2 or after_wait(text)))):
        return
    t=w["end"]
    a=reader.case["actions"][:t]
    moves="".join("SFLR"[i] for i in a)
    # Anchor the walk, preserve the last substantive turn and a near approach.
    runs=list(re.finditer("L{3,}|R{3,}",moves))
    ids=[0,t,max(0,t-4),t//2]
    if runs:
        ids.extend([runs[-1].start(),runs[-1].end()])
    for n in (1,3,5,7):
        if len(set(ids))>=8:
            break
        ids.append(round(t*n/8))
    ids=sorted(set(ids))
    x=reader.ask("spatial",SPATIAL,dict(instruction=text,commands=moves,current=t),ids,
            dict(requirement={"type":"string"},approach={"type":"string"},current={"type":"string"},
                 result=enum("met","unfinished","bypassed","relation","unclear")))
    w["spatial"]=dict(x,views=ids,previous=w["stop_level"],threshold=threshold)
    phrase=x["requirement"].casefold().strip(' ."')
    if not phrase or phrase not in text.casefold() or not tail:
        return
    if phrase not in tail.casefold() and tail.casefold() not in phrase:
        return
    if x["result"] in ("bypassed","relation","unfinished"):
        corroborated=(w["read"]["stop"] in ("elsewhere","short")
                      and w["endpoint"]["position"] in ("outside","wrong_place"))
        w["stop_level"]=max(w["stop_level"],2 if corroborated else 1)
    elif x["result"]=="met" and after_wait(text) and phrase in after_wait(text).casefold():
        # The wrong landmark of an earlier stop can account for an apparent
        # contradiction. Both later readers must agree on the final location.
        if w.get("final_review",{}).get("judgment")=="local":
            w["stop_level"]=min(w["stop_level"],1)


HYPOTHESIS = """You are auditing a live walk for the earliest concrete sign of
taking the wrong branch. Test a possible error, not the overall mood of the
scene. Read the ordered instruction and the chronological observation log.
The log is fallible. Its captions can repeat after a location has changed.
Use the current image to challenge stale captions. F is a forward command,
L/R are turns. Look at the path actually followed: a different doorway, a
required turn that was passed, a room reached out of order, or walking away
from a previously reached stopping point. Would continuing in this direction
require correcting an already executed move? Name the strongest such case,
even if it needs further visual verification. A goal merely being out of sight,
a pending turn with no movement past it, or the next room still ahead is not
an executed error.
Return JSON with keys "clause" (short verbatim instruction fragment),
"issue" (one specific competing transition in at most 25 words, or "none"),
"kind" ("passed", "branch", "reverse", or "none").
Use "none" when no observed transition suggests such a violation."""

TRACE = """Match a specific route requirement to the observed walk. These
are chronological views. F is a forward command, L/R are rotation commands.
Compare the physical travel before and after the marked frame. Facing a
required opening or moving closer to a turning point is normal progress until
the walker actually goes past it. Check if the indicated change of direction
is already happening. A matching turn may be outside the sampled images;
look at the actual commands as well. Small steering corrections can add up.
Distinguish seeing a room, crossing its threshold and leaving it. Use positive
visual evidence. The rest of the route may simply be pending.
Output JSON with "earlier" (the earlier location and cue), "later" (the
current location relative to it), and "state" from these options:
"approaching" if this cue is still ahead or the turn is just being set up,
"followed" if the movement is consistent with the requirement,
"unknown" if evidence is insufficient,
"past" if a specific required turn or final target was passed without taking it,
"different" if the walk took another branch or crossed into an incompatible area,
"returning" if the walk retraced a completed segment without being asked.
Use the last three only when actually travelling contrary to the instruction."""


def follow_up(reader,w,history):
    pending=getattr(reader,"pending_event",None)
    if pending is None:
        return
    anchor,start,clause,kind=pending
    end=w["end"]
    a=reader.case["actions"][:end]
    if a[anchor:end].count(1)<4 and not w["stop"]:
        return
    reader.pending_event=None
    if (w["stop"] or w["route_level"]>=2 or any(p["route_level"]>=2 for p in history)):
        return
    ids=sorted(set([0,start,(start+anchor)//2,max(start,anchor-4),anchor,
                    (anchor+end)//2,max(anchor,end-1),end]))
    data=dict(instruction=reader.case["instruction"],clause=clause,
              commands="".join("SFLR"[i] for i in a),marked_frame=anchor,current=end)
    q=reader.ask("trace_event",TRACE,data,ids,dict(earlier={"type":"string"},later={"type":"string"},
            state=enum("approaching","followed","unknown","past","different","returning")))
    w["trace_event"]=dict(q,previous=w["route_level"],views=ids,anchor=anchor,prior_kind=kind)
    if q["state"] in ("approaching","followed","unknown"):
        return
    corresponding={"passed":"past","branch":"different","reverse":"returning"}
    w["route_level"]=max(w["route_level"],2 if corresponding[kind]==q["state"] else 1)


def examine(reader,w,history):
    """Try to refute a specific predicted error rather than a general alarm."""
    if w["stop"] or w["route_level"]>=2 or any(p["route_level"]>=2 for p in history):
        return
    # Restrict the extra memory query to language that can select a branch
    # or a repeated instance. Absence of the trigger cannot cause an alarm.
    if not re.search(r"\b(?:left|right|leftmost|rightmost|turn|first|second|third|last|again|back)\b",
                     reader.case["instruction"],re.I):
        return
    t=w["end"]
    start=getattr(reader,"last_exam",0)
    moves=reader.case["actions"][start:t]
    steps=[i+1 for i,a in enumerate(moves,start=start) if a==1]
    if len(steps)<15:
        return
    recent=history[-3:]+[w]
    repeated=len({p["read"]["observed"].strip().casefold() for p in recent})<len(recent)
    repeated_goal=len({p["read"]["next_requirement"].strip().casefold() for p in recent})<=2
    if not (repeated or repeated_goal or len(steps)>=25):
        return
    reader.last_exam=t
    # Do not give the monitor's route label or its proposed next clause.
    facts=[]
    for p in history+[w]:
        row=p["read"]["observed"]
        if facts and facts[-1]["seen"]==row:
            facts[-1]["through"]=p["end"]
        else:
            facts.append(dict(frame=p["end"],seen=row))
        blind=p.get("audit",{}).get("blind",{})
        if blind:
            facts[-1]["place"]=blind["camera_location"]
    if len(facts)>7:
        facts=facts[:2]+facts[-5:]
    text=reader.case["instruction"]
    data=dict(instruction=text,recent_start=start,
              recent_commands="".join("SFLR"[a] for a in moves),observations=facts,current=t)
    q=reader.ask("hypothesis",HYPOTHESIS,data,[t],
            dict(clause={"type":"string"},issue={"type":"string"},
                 kind=enum("passed","branch","reverse","none")))
    w["hypothesis"]=dict(q,previous=w["route_level"],since=start)
    clause=q["clause"].strip(' ."').casefold()
    if (q["kind"]=="none" or not clause or clause not in text.casefold()
            or q["issue"].strip(' .').casefold() in ("","none","unknown")):
        return
    reader.pending_event=(t,start,q["clause"],q["kind"])


SEGMENT = """You receive the original navigation instruction, the completed
part at the start of this segment, then front images in chronological order.
The first image shows where this segment starts, the last where it ends.
Using the prior progress and the actual changes in the images, decide whether
the actions taken complied with the instruction, in order.
Return JSON with keys "verdict" and "prefix".
If the robot went off route use "OFF_ROUTE" and an empty string as prefix.
If it stayed on route use "ON_ROUTE" and copy the completed instruction prefix
at the last view. Copy from the START of the original text through the LAST
action actually completed. Repeat the prior prefix exactly if no further
action was completed. Do not include a requirement just because it is visible
or could be done next. Do not guess a final stopping decision."""


def word_list(text):
    return re.findall("[a-z0-9]+",text.casefold())


def segment_progress(reader,w,history):
    # Use real movement boundaries instead of an additional visual selection
    # and deduplication model. The segment judge is not told of a STOP proposal.
    if w["stop"] or w["route_level"]>=2 or any(p["route_level"]>=2 for p in history):
        return
    end=w["end"]
    a=reader.case["actions"][:end]
    last=getattr(reader,"segment_checked",None)
    since=0 if last is None else last
    advanced=a[since:end].count(1)
    if not (advanced>=10 or (advanced>=5 and
            (last is None or end-since>=15 or getattr(reader,"last_conflict",False)))):
        return
    start=getattr(reader,"segment_start",0)
    prefix=getattr(reader,"segment_prefix","")
    updates=getattr(reader,"segment_updates",0)
    text=reader.case["instruction"]
    ids=sorted(set(start+round((end-start)*j/7) for j in range(8)))
    answer=reader.ask("segment_progress",SEGMENT,dict(instruction=text,completed=prefix,start=start,end=end),
                      ids,dict(verdict=enum("ON_ROUTE","OFF_ROUTE"),prefix={"type":"string"}))
    reader.segment_checked=end
    old=word_list(prefix)
    full=word_list(text)
    new=word_list(answer["prefix"])
    valid=(len(old)<=len(new)<=len(full) and new==full[:len(new)])
    conflict=answer["verdict"]=="OFF_ROUTE"
    record=dict(answer,start=start,views=ids,prior=prefix,updates=updates,
                previous_route=w["route_level"],previous_stop=w["stop_level"],
                valid=(valid and not conflict),complete=(valid and not conflict and new==full))
    w["segment"]=record
    if not conflict and valid:
        if len(new)>len(old):
            reader.segment_updates=updates+1
            match=list(re.finditer(r"[a-z0-9]+",text,re.I))[len(new)-1]
            reader.segment_prefix=text[:match.end()] if len(new)<len(full) else text
        reader.segment_start=end
    previous_conflict=getattr(reader,"last_conflict",False)
    reader.last_conflict=conflict
    if not conflict or advanced<5:
        return
    # Segment warnings never count as independent corroboration. Inspect
    # only the main reader's original observations and pre-segment verdict.
    recent=history[-2:]+[w]
    primary=sum(bool(p["initial"] or p.get("segment",{}).get(
        "previous_route",p["route_level"])) for p in recent)
    grounded=False
    for p in recent:
        h=p.get("hypothesis")
        if h and h["kind"]!="none" and h["issue"].strip(' .').casefold() not in ("","none","unknown"):
            quote=h["clause"].strip(' ."').casefold()
            if quote and quote in text.casefold():
                grounded=True
    pending=bool(old) and old!=full
    record.update(repeated=previous_conflict,primary=primary,challenge=grounded,pending=pending)
    if not previous_conflict:
        return
    if (grounded and (primary or pending)) or primary>=2:
        w["route_level"]=2
    elif pending or primary or grounded:
        w["route_level"]=max(1,w["route_level"])


def run(reader):
    history=[]
    last=-1
    for w in monitor(reader):
        last=check_path(reader,w,history,last)
        confirm_motion(reader,w,history)
        evidence(reader,w)
        check_stop(reader,w)
        check_order(reader,w)
        check_wait(reader,w,history)
        check_goal(reader,w,history)
        boundary(reader,w)
        spatial(reader,w)
        follow_up(reader,w,history)
        examine(reader,w,history)
        if (w["stop"] and not w["stop_level"] and w["read"]["stop"] in ("short","elsewhere")
                and w["endpoint"]["position"] in ("outside","wrong_place")
                and any("pending_turn" in p for p in history) and "final_review" not in w):
            w["stop_level"]=1
            w["unresolved_stop"]=True
        segment_progress(reader,w,history)
        history.append(w)
        yield w

