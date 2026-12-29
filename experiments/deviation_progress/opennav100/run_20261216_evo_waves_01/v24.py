"""Reacquire spatial facts without allowing generated history to answer for the images."""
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


def goal_words(instruction):
    clauses=re.split(r"\b(?:stop|wait|stand)\b",instruction,flags=re.I)
    # Avoid reusing an intermediate landmark when the last clause just says STOP.
    tail=clauses[-1].strip(" .")
    if len(clauses)==1:
        tail=re.split(r"[.!?]|,\s*then\s+|\b(?:and|to)\s+(?:enter|reach|approach)\b",tail,flags=re.I)[-1]
    return nouns(tail)-{"hall","corridor","passage","another","other"}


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
               (endpoint in ("arrived","unclear") and w["read"]["stop"] in ("short","elsewhere")))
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
        elif endpoint in ("arrived","unclear") and ((outcome=="unfinished" and w["read"]["stop"]=="short")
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



CHANGE = """Trace the ordered route using the labelled images and the physical
action prefix (F forward command, L/R a turn). No assumption of an error.
Locate the last unambiguous requirement of the instruction that the walk
satisfied. Contrast the strongest reading consistent with the walk against
one possible departure. Determine the current camera's actual place or travel.
JSON keys: "quote" (verbatim requirement under examination), "evidence"
(short specific earlier-to-current transition), "state" (one of "on_track",
"not_enough", "missed_exit", "wrong_space", "went_past", "backtrack").
The last four require positive visual evidence of an actual contradiction.
Moving along the approach, an alignment turn, looking into a room or not yet
seeing a landmark is not enough. A required stop at a specific entry may have
been bypassed. If the destination is simply inside a room, crossing it and
exiting again is different from looking around within it. Use "not_enough"
when no visible transition establishes a definite violation."""

def probe(reader,w,hist):
    if w["stop"] or w["route_level"]==2 or len(hist)<2:
        return
    prev=hist[-1]
    end=w["end"]
    a=reader.case["actions"]
    last=getattr(reader,"last_probe",None)
    if last is not None and a[last:end].count(1)<12:
        return
    if getattr(reader,"probes",0)>=2:
        return
    recent=hist[-3:]+[w]
    facts=[q["read"] for q in recent]
    pending=[x["next_requirement"].strip().casefold() for x in facts]
    stalled=len(pending)>=4 and len(set(pending))==1
    concern=(w["initial"]>0 or bool(prev["initial"]) or w["route_level"]>0)
    moved_on=any(re.match("^(wait|stop|stand) ",p) for p in pending[:-1])
    if not (stalled or concern or moved_on):
        return
    start=recent[0]["start"]
    fs=[i+1 for i in range(start,end) if a[i]==1]
    if len(fs)<10:
        return
    reader.last_probe=end
    reader.probes=getattr(reader,"probes",0)+1
    # Save the extra check for gaps in the primary monitor. A second label
    # from the same model cannot by itself prove that a turn was completed.
    if w["initial"] or w["route_level"]:
        return
    ids=sorted(set([0,start,fs[0],fs[len(fs)//2],fs[-3],prev["end"],end,recent[0]["end"]]))
    data=dict(original=reader.case["instruction"],segment_start=start,end=end,
              actions="".join("SFLR"[i] for i in a[start:end]))
    q=reader.ask("independent",CHANGE,data,ids,dict(quote={"type":"string"},evidence={"type":"string"},
            state=enum("on_track","not_enough","missed_exit","wrong_space","went_past","backtrack")))
    w["probe"]=dict(q,previous=w["route_level"],views=ids)
    cite=q["quote"].strip(' ."').casefold()
    if q["state"] in ("on_track","not_enough") or not cite or cite not in data["original"].casefold():
        return
    w["route_level"]=1



LONG_WALK = """These are chronological images of a walk that is still under way.
Locate the instruction step that the camera is ACTUALLY executing, even if it
happened earlier in the text. Reconstruct the spaces the walk passed through
between the labelled views. F = forward command, L/R = rotate. Commands do not
establish displacement. Assess whether the walk is taking a compatible path.
The walk may legitimately go around furnishings, look back briefly or make a
large turn at the requested room. A landmark not yet visible proves nothing.
Use JSON with exactly four keys.
"before": an earlier distinctive location and approximate frame.
"now": the location or direction of actual travel near the end.
"clause": the exact short phrase from the instruction being followed or violated.
"status": choose one of
"progress" = continuing along a plausible route or scanning near the right place,
"unknown" = no clear spatial evidence,
"returned" = now retracing a completed stretch without an instruction to return,
"skipped" = walked past a required stop or turn and kept going,
"incompatible" = committed to a different room or path, beyond a required branch.
The last three require actual visible movement and identifiable contradiction.
Keep the two view descriptions short, with a concrete feature in each."""

SECOND_VIEW = """Compare the earlier and recent images from a walk in order.
Describe the latest change of location and whether the route permits it.
A change in viewing angle alone is not a change of location. A named goal may
still be ahead. Check for an opening or landmark that fixes the robot's place
on the required path and hence rules out a legitimate turn or detour.
Respond with JSON. "fact" is one concise before-to-after visual observation.
"travel" is "required" for a plausible approach, "unclear" without sufficient
visual evidence, or one of "back_again", "past_requirement", "other_space"
only when actually returning along the route without being asked, moving away
from a previously reached requirement, or entering an incompatible area."""


def long_walk(reader,w,history):
    """Schedule from the action prefix and persistence of a requirement only."""
    if w["stop"] or not history or getattr(reader,"long_checks",0)>=2:
        return
    t=w["end"]
    a=reader.case["actions"][:t]
    moves="".join("SFLR"[i] for i in a)
    current=w["read"]["next_requirement"].strip().casefold()
    same=t
    if current:
        for p in reversed(history):
            if p["read"]["next_requirement"].strip().casefold()!=current:
                break
            same=p["end"]
    previous=getattr(reader,"long_at",None)
    if previous is not None and a[previous:t].count(1)<15:
        return
    turn=None
    for tr in re.finditer(r"L{8,}|R{8,}",moves):
        if (a[:tr.start()].count(1)>=4 and a[tr.end():].count(1)>=4
                and (previous is None or tr.end()>previous)):
            turn=tr
    if turn is None and a[same:t].count(1)<30:
        return
    if w["route_level"]==2:
        return
    if turn:
        old=[j for j in range(turn.start()) if a[j]==1]
        first=old[-15:][0]
        pivot=turn.start()
        check=turn.end()
        reason="turn_and_move"
    else:
        first=same
        pivot=(t+first)//2
        check=(pivot+t)//2
        reason="unchanged_requirement"
    ids=sorted(set([0,first,(first+pivot)//2,pivot,check,(check+t)//2,history[-1]["end"],t]))
    reader.long_at=t
    reader.long_checks=getattr(reader,"long_checks",0)+1
    data=dict(instruction=reader.case["instruction"],commands=moves,current_frame=t)
    q=reader.ask("long_walk",LONG_WALK,data,ids,
            dict(before={"type":"string"},now={"type":"string"},clause={"type":"string"},
                 status=enum("progress","unknown","returned","skipped","incompatible")))
    w["long_walk"]=dict(q,reason=reason,previous=w["route_level"],views=ids,since=first)
    clause=q["clause"].strip(' ."').casefold()
    if q["status"] in ("progress","unknown") or not clause or clause not in data["instruction"].casefold():
        return
    # Use differently sampled views, without passing either previous answer.
    ids=sorted(set([first+(t-first)*i//6 for i in range(7)]+[t]))
    x=reader.ask("second_view",SECOND_VIEW,dict(instruction=data["instruction"]),ids,
            dict(fact={"type":"string"},
                 travel=enum("required","unclear","back_again","past_requirement","other_space")))
    w["second_view"]=dict(x,views=ids)
    match={"returned":"back_again","skipped":"past_requirement","incompatible":"other_space"}
    if match[q["status"]]==x["travel"]:
        w["route_level"]=2
    elif x["travel"]!="required":
        w["route_level"]=max(1,w["route_level"])



REFRESH = """Work like a witness comparing snapshots. Use ONLY the labelled views
and physical actions, in time order. F means an attempted step, L/R mean turns.
First describe the first, middle and CURRENT places with specific textures or
objects. A repeated room appearance need not be the same place. Then match the
actual path to the exact instruction. Be alert to a missing turn or a stop
landmark that has fallen behind. A visible side opening is not proof of entry.
A clear mismatch needs a positive observation inconsistent with the instruction.
Do not simply assume the path is correct or that leaving a room is an error.
Do NOT mark the end of an unfinished approach as a missed stop.
Return JSON. "from_view" and "through_view" describe an initial and an
intermediate feature. "last_view" describes what is actually ahead or beside
the camera in the final view. Use fewer than 15 words each.
"anchor" is an exact quote from the instruction that can be checked now.
"contrast" names a specific difference from the expected path, or "none".
"finding" must be one of
"consistent" = compatible including minor corrections or an ongoing approach,
"uncertain" = alternatives indistinguishable or evidence missing,
"passed" = a specific required turn or the stopping point has been left behind,
"wrong_way" = the camera actually advanced into a conflicting room or branch,
"reversed" = went back along the previous segment without a required return."""


def refresh(reader,w,history):
    """Reacquire long-range facts with no prior generated captions."""
    if w["stop"] or w["route_level"]>=2 or any(p["route_level"]>=2 for p in history):
        return
    t=w["end"]
    start=getattr(reader,"last_refresh",0)
    moves=reader.case["actions"][start:t]
    steps=[i+1 for i,a in enumerate(moves,start=start) if a==1]
    if len(steps)<15:
        return
    recent=history[-3:]+[w]
    repeated=len({p["read"]["observed"].strip().casefold() for p in recent})<len(recent)
    repeated_goal=len({p["read"]["next_requirement"].strip().casefold() for p in recent})<=2
    if not (repeated or repeated_goal or len(steps)>=25):
        return
    reader.last_refresh=t
    # Cover the whole executed prefix, keeping both sides of the largest
    # rotation in the new segment. The last and an older image are mandatory.
    seq="".join("SFLR"[i] for i in moves)
    boundary=max(re.finditer(r"L+|R+",seq),key=lambda q:len(q.group()),default=None)
    refs=[0,start,t,steps[len(steps)//2],steps[-4]]
    if boundary is not None and len(boundary.group())>=3:
        refs.extend([start+boundary.start(),start+boundary.end()])
    for j in (1,3,2):
        if len(set(refs))>=8:
            break
        refs.append(steps[len(steps)*j//4])
    ids=sorted(set(refs))
    data=dict(instruction=reader.case["instruction"],start=start,executed=seq,end=t)
    q=reader.ask("refresh",REFRESH,data,ids,
            dict(from_view={"type":"string"},through_view={"type":"string"},last_view={"type":"string"},
                 anchor={"type":"string"},contrast={"type":"string"},
                 finding=enum("consistent","uncertain","passed","wrong_way","reversed")))
    w["refresh"]=dict(q,previous=w["route_level"],views=ids,start=start,
                      repeated=repeated,repeated_goal=repeated_goal)
    clause=q["anchor"].strip(' ."').casefold()
    if (q["finding"] in ("consistent","uncertain") or not clause or clause not in data["instruction"].casefold()
            or q["contrast"].strip(' .').casefold() in ("","none","unknown")):
        return
    # Search for counterevidence on the recent segment. Never pass the
    # proposed contradiction to the second reader.
    ids=sorted(set([start+(t-start)*i//6 for i in range(7)]))
    x=reader.ask("second_view",SECOND_VIEW,dict(instruction=data["instruction"]),ids,
            dict(fact={"type":"string"},
                 travel=enum("required","unclear","back_again","past_requirement","other_space")))
    w["refresh_review"]=dict(x,views=ids)
    match={"reversed":"back_again","passed":"past_requirement","wrong_way":"other_space"}
    if match[q["finding"]]==x["travel"]:
        w["route_level"]=2
    elif x["travel"]!="required":
        w["route_level"]=max(1,w["route_level"])


def run(reader):
    history=[]
    last=-1
    for w in v11(reader):
        last=check_path(reader,w,history,last)
        confirm_motion(reader,w,history)
        evidence(reader,w)
        check_stop(reader,w)
        check_order(reader,w)
        check_wait(reader,w,history)
        probe(reader,w,history)
        long_walk(reader,w,history)
        refresh(reader,w,history)
        check_goal(reader,w,history)
        if (w["stop"] and not w["stop_level"] and w["read"]["stop"] in ("short","elsewhere")
                and w["endpoint"]["position"] in ("outside","wrong_place")
                and any("pending_turn" in p for p in history) and "final_review" not in w):
            w["stop_level"]=1
            w["unresolved_stop"]=True
        history.append(w)
        yield w

