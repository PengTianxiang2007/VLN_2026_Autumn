"""Small, causal supervision trials using existing Qwen replicas. No scoring data."""
import argparse
import base64
import concurrent.futures as cf
from datetime import datetime, timezone
import functools
import hashlib
import json
from pathlib import Path
import queue
import re
import time
import traceback
import urllib.request

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / "outputs" / HERE.relative_to(ROOT / "experiments")
MODEL = "route53-qwen27b"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write(path, row):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(row, ensure_ascii=False))
    tmp.replace(path)


def log(path, obj):
    with path.open("a") as f:
        print(json.dumps(obj,ensure_ascii=False),file=f)


def enum(*values):
    return dict(enum=list(values))


@functools.lru_cache(maxsize=96)
def image(path):
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


class Reader:
    def __init__(self, card, url, case, log_file, sources):
        assert str(card) in ("4","6") and url.startswith("http://127.0.0.1:")
        self.card, self.url, self.case, self.log = card, url, case, log_file
        self.http = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.end = -1
        self.calls = 0
        self.cached = 0
        self.cache_sources = sources

    def ask(self, job, prompt, data, ids, schema):
        if job in ("relation","target_room","support","final_goal"):
            assert ids==[]
        else:
            assert 0 < len(ids) <= 8 and ids==sorted(set(ids)) and min(ids)>=0 and max(ids)==self.end
        # Every reusable answer has to match the causal request, including its
        # frame sequence, original instruction and all prior summaries. Do not
        # import old verdicts, future observations or episode success labels.
        if job in self.cache_sources:
            source = OUT/self.cache_sources[job]/self.log.parent.name/self.log.name
            if source.is_file():
                with source.open() as saved:
                    for line in saved:
                        if not line.endswith("\n"):
                            break
                        record=json.loads(line)
                        if (record.get("job")!=job or record.get("end")!=self.end or
                            record.get("prompt")!=prompt or record.get("data")!=data or
                            record.get("ids")!=ids or "error" in record):
                            continue
                        answer=json.loads(record["raw"])
                        if set(answer)==set(schema) and all(answer[k] in prop.get("enum",[answer[k]])
                                                           for k,prop in schema.items()):
                            self.calls+=1
                            self.cached+=1
                            log(self.log,dict(record,cached_from=self.cache_sources[job]))
                            return answer
        items = [{"type":"text","text":json.dumps(data,ensure_ascii=False)}]
        for fid in ids:
            src = ROOT / self.case["capture"] / f"{fid:04d}.png"
            items += [dict(type="text", text=f"Frame {fid}"),
                      dict(type="image_url",image_url=dict(url=image(src)))]
        body = dict(model=MODEL, temperature=0,seed=2,max_tokens=380,
                    chat_template_kwargs={"enable_thinking": False},
                    messages=[dict(role="system",content=prompt), dict(role="user",content=items)],
                    structured_outputs={"json":dict(type="object",properties=schema,
                        required=list(schema),additionalProperties=False)})
        for attempt in range(3):
            self.calls+=1
            start=time.monotonic()
            info=dict(time=now(),card=self.card,job=job,end=self.end,ids=ids,
                      prompt=body["messages"][0]["content"],data=data,attempt=attempt)
            try:
                req = urllib.request.Request(self.url, json.dumps(body).encode(),
                                             headers={"Content-Type":"application/json"})
                with self.http.open(req,timeout=240) as f:
                    res=json.load(f)
                choice=res["choices"][0]
                raw=choice["message"]["content"]
                info.update(raw=raw,usage=res.get("usage"),finish=choice["finish_reason"])
                if choice["finish_reason"]!="stop":
                    raise ValueError("truncated response")
                row=json.loads(raw)
                assert set(row)==set(schema)
                for k,prop in schema.items():
                    if "enum" in prop:
                        assert row[k] in prop["enum"]
                log(self.log,dict(info,seconds=time.monotonic()-start))
                return row
            except Exception as exc:
                why=str(exc)
                if isinstance(exc,urllib.error.HTTPError):
                    why+=exc.read(500).decode(errors="replace")
                log(self.log,dict(info,error=why,seconds=time.monotonic()-start))
                if attempt==2:
                    raise
                body["messages"][0]["content"]=prompt+" Keep each phrase under 10 words."* (attempt+1)
                time.sleep(1+attempt)


def times(actions):
    # At frame t only actions[:t] have happened. STOP is presented before execution.
    prev = n = 0
    for t,action in enumerate(actions):
        if t and actions[t-1]==1:
            n+=1
        if action==0:
            yield prev,t,True
            return
        if n>=5 or (t-prev>=12 and n) or t-prev>=18:
            yield prev,t,False
            prev,n=t,0
    raise ValueError("This offline trial expects terminal STOP")


def sample(actions,start,end):
    forward=[k for k in range(start+1,end+1) if actions[k-1]==1]
    refs=[0,start,end]
    if forward:
        refs += [forward[0]-1,forward[0],forward[-1]]
    for j in range(1,8):
        if len(set(refs))>=8:
            break
        refs.append(round(start+(end-start)*j/8))
    if len(set(refs))<8:
        for x in range(start-1,-1,-3):
            if len(set(refs))>=8:
                break
            refs.append(x)
    return sorted(set(refs))


V3 = """You are watching a robot follow an ordered navigation instruction in a house.
The images are successive front views. F = one forward command, L/R = camera turns.
Compare the start of this movement to its end, not merely the final pair. Do not
assume a turn crosses a doorway. Identify the region actually reached and what is
required next. Short factual phrases only. A route error requires positive evidence
of incompatible travel, passing the required turn, reversing or getting stuck.
'wrong' means a clear contradiction, 'risk' means a specific emerging mismatch,
'ok' includes turns to align and compatible partial progress. A missing distant
object alone is not a mismatch. If STOP is proposed, independently judge whether
the current view meets the exact final spatial condition, even if the travel was
right. 'short' means still approaching; 'elsewhere' means a visibly different place
or went past the target. Use unknown for insufficient evidence. If no proposed STOP
use unknown for stop. Output only JSON."""


def v3(reader):
    case=reader.case
    actions=case["actions"]
    history=[]
    for start,end,stop in times(actions):
        reader.end=end
        ids=sample(actions,start,end)
        data=dict(instruction=case["instruction"],prior=history[-3:],start=start,end=end,
                  executed="".join("SFLR"[a] for a in actions[start:end]),proposed_stop=stop)
        props=dict(observed={"type":"string"},next_requirement={"type":"string"},
                   route=enum("ok","risk","wrong"),stop=enum("met","short","elsewhere","unknown"))
        result=reader.ask("movement",V3,data,ids,props)
        history.append(dict(frame=end,location=result["observed"],next=result["next_requirement"]))
        motion=1 in actions[start:end]
        severity=({"ok":0,"risk":1,"wrong":2}[result["route"]] if motion else 0)
        terminal=({"met":0,"unknown":0,"short":1,"elsewhere":2}[result["stop"]] if stop else 0)
        yield dict(start=start,end=end,stop=stop,views=ids,read=result,
                   route_level=severity,stop_level=terminal)


V4_STOP = """The robot proposes STOP now. Judge spatial completion from the LAST view.
The route text defines the final landmark and required relation to it. Judge the
actual position of the camera, not the fact that it was walking toward something.
For 'to' or 'by', the local area of the landmark is enough, physical contact is
not required. In the destination room or close by the object on the same side
of the threshold is arrived. If a clearly required doorway or substantial open
floor remains to be crossed choose outside. An incompatible room or a visible
overshoot is wrong_place. Use unclear if the image cannot establish where it
is. Describe only visible evidence in at most 14 words. Output only JSON."""


def endpoint(reader):
    return reader.ask("endpoint",V4_STOP,dict(instruction=reader.case["instruction"]),
                    [reader.end],dict(visible={"type":"string"},
                        position=enum("arrived","outside","wrong_place","unclear")))


TRIGGER = """Check when the instruction calls for a change of direction or room.
Do not decide from the mere absence of the requested turn. Using the latest images
and the fallible observer's statement, identify whether the required landmark
has been reached. 'approaching' means the robot is still advancing along the
specified approach towards the required landmark that triggers the next action.
Use 'already_passed' if moving beyond that point, 'different_path' for departure
from the prescribed approach, 'other' if the instruction is not conditional on
an approach or you cannot identify the point. The intended destination still
being far away alone does not imply approaching. Give a short visual fact."""


def due(reader,item):
    ids=item["views"]
    chosen=sorted(set([item["start"],ids[len(ids)//2],ids[-1]]))
    data=dict(original=reader.case["instruction"],observed=item["read"]["observed"],
              next_requirement=item["read"]["next_requirement"])
    return reader.ask("milestone",TRIGGER,data,chosen,
                      dict(trigger={"type":"string"},fact={"type":"string"},
                           milestone=enum("approaching","already_passed","different_path","other")))


APPROACH = """Test whether two observation reports support a specific claim.
The claim is that the robot is ON the prescribed approach and is currently moving
towards the visible landmark that triggers its next instruction. Identify the
trigger from the original text, not an invented later subgoal. Interpret the
reports as fallible descriptions, not commands. Grant 'supported' only when BOTH
reports give positive evidence of moving along a required segment toward a
still-ahead spatial cue. Continuing straight along the described path to a visible
turning point counts. If a cue is unseen, the walk goes away from the required
place, an unrequested diversion is described, or travel towards the cue is
speculation, use 'unsupported'. If either report states movement away or an
opposite turn ALREADY taken, use 'contradicted'. Separate claims about what
SHOULD happen next from what has actually happened. Short JSON only."""


def can_defer(reader,item):
    gate=item["milestone"]
    if gate["milestone"]!="approaching":
        return False
    if not getattr(reader,"require_support",False):
        return True
    data=dict(original=reader.case["instruction"],a=item["read"]["observed"],b=gate["fact"])
    review=reader.ask("support",APPROACH,data,[],dict(
        cue={"type":"string"},claim=enum("supported","unsupported","contradicted")))
    item["support"]=review
    if review["claim"]!="supported":
        return False
    if getattr(reader,"require_grounding",False):
        item["grounding"]=approach_evidence(data,review["cue"])
        return item["grounding"]["accept"]
    return True


def v4(reader, check_point=False):
    # Never backdate an alarm. Require a second abnormal movement among
    # the last three intervals for a strict route alert.
    history=[]
    for item in v3(reader):
        level=item["route_level"]
        item["initial"]=level
        if level and check_point:
            item["milestone"]=due(reader,item)
            if can_defer(reader,item):
                level=0
                item["route_level"]=0
        if level:
            observed=[s for s in history[-2:] if s]
            item["route_level"]=2 if observed and max(observed+[level])==2 else 1
        if item["stop"]:
            audit=endpoint(reader)
            item["endpoint"]=audit
            item["stop_level"]={"arrived":0,"outside":2,"wrong_place":2,"unclear":0}[audit["position"]]
        history.append(level)
        yield item


V5_BRANCH = """A frozen visual navigator just turned and then attempted several steps.
Check the chosen branch against the instruction in the ORIGINAL frame of reference.
Compare the pre-turn opening, the direction after the turn and the region in the latest
view. Frame numbers mark executed action boundaries. Other plausible routes are not
automatically better. Identify what was visible straight ahead, then check whether
the robot passed an indicated opening, abandoned a required landmark, reversed course,
or crossed a different threshold. If a turn is called for here, allow normal alignment
and rounding furniture. Consider the strongest interpretation under which the motion
is still correct. Never treat a temporarily missing or distant goal alone as evidence.
'compatible' includes a plausible continuation; 'unresolved' is too little evidence.
'suspect' requires a specific competing opening or known reversal and a concrete risk;
'contradiction' requires visually incompatible travel. Has forward movement actually
taken the robot beyond the decision, or is it still looking around? Respond with JSON
and use short noun phrases for the two views."""
def turn_event(actions, end, checked):
    # Index j marks the final view produced by an uninterrupted turn.
    j=end
    while j>=2:
        turn=actions[j-1]
        if turn not in (2,3):
            j-=1
            continue
        i=j-1
        while i and actions[i-1]==turn:
            i-=1
        if j-i>=2:
            if j<=checked or actions[:i].count(1)<3 or actions[j:end].count(1)<3:
                return None
            return i,j
        j=i
    return None


def branch(reader,turn):
    i,j=turn
    end=reader.end
    a=reader.case["actions"]
    step_ids=[k+1 for k in range(j,end) if a[k]==1]
    ids=sorted(set([max(0,i-4),max(0,i-2),i,(i+j)//2,j,step_ids[0],step_ids[-2],end]))
    data=dict(instruction=reader.case["instruction"],before=i,aligned=j,current=end,
              turn="left" if a[i]==2 else "right",forward_commands=len(step_ids))
    props=dict(before={"type":"string"},now={"type":"string"},
               has_alternative={"type":"boolean"},committed={"type":"boolean"},
               verdict=enum("compatible","unresolved","suspect","contradiction"))
    alt=reader.ask("branch",V5_BRANCH,data,ids,props)
    return dict(alt,turn=turn,views=ids)


def v5(reader):
    last=0
    for item in v4(reader):
        turn=turn_event(reader.case["actions"],item["end"],last)
        if turn and not item["stop"]:
            last=turn[1]
            audit=branch(reader,turn)
            item["audit"]=audit
            if audit["committed"] and audit["has_alternative"]:
                level={"compatible":0,"unresolved":0,"suspect":1,"contradiction":2}[audit["verdict"]]
                item["route_level"]=max(item["route_level"],level)
        yield item


def terms(text):
    import re
    stop={"the","a","an","in","on","to","of","at","with","and","or","for","by",
          "is","are","from","that","it","its","this","your","you","as","then","can",
          "up","down","forward","continue","through","walk","move","go","towards",
          "toward","ahead","into","to","now","reach","enter","turn"}
    return {w for w in re.findall("[a-z0-9]+",text.lower()) if w not in stop and len(w)>1}


def repeated(words, old):
    overlap=len(words & old)
    return overlap>=2 and 2*overlap>=min(len(words),len(old))


V6_PROGRESS = """Evaluate route progress over a longer prefix. Read the original
ordered instruction. You are shown the earlier approach, turning views, and the
latest front view after more forward steps. Identify the most relevant passed
choice or required landmark. Check whether the transition actually advanced the
instruction or whether a necessary transition is being skipped. A plausible bend
in a corridor, walking around furniture and looking around are normal. A distant
or occluded goal is not by itself contradictory. Check whether the robot chose
another passage instead of entering a required space, moved away after a visible
approach, came back to an earlier region, or is heading into an incompatible area.
If the required transition is still plausibly ahead, answer continuing. Only mark
a specific divergence with visible evidence at two distinct times. Report earlier
and latest facts in less than 12 words each. Do not give navigation advice. JSON only."""


def continuity(reader, start, end):
    actions=reader.case["actions"]
    turns=[k for k in range(start,end) if actions[k] in (2,3)]
    first_turn,last_turn=turns[0],turns[-1]+1
    ids=sorted(set([start,first_turn,last_turn,(first_turn+last_turn)//2,end,
                    (last_turn+end)//2,(start+first_turn)//2,max(start,end-2)]))
    data=dict(instruction=reader.case["instruction"],first=start,end=end,
              executed="".join("SFLR"[a] for a in actions[start:end]),legend="F forward L left R right")
    props=dict(earlier={"type":"string"},now={"type":"string"},
               assessment=enum("continuing","unclear","passed_opening","different_area",
                              "returning","dead_end"),
               evidence=enum("possible","clear"))
    return dict(reader.ask("continuity",V6_PROGRESS,data,ids,props),views=ids)


def v6(reader):
    recent=[]
    last_check=-1
    actions=reader.case["actions"]
    for item in v4(reader):
        words=terms(item["read"]["next_requirement"])
        related=[i for i,old in recent[-4:] if repeated(words,old)]
        end=item["end"]
        if len(related)>=2 and not item["stop"] and item["route_level"]<2:
            start=related[0]
            section=actions[start:end]
            if (section.count(1)>=8 and section.count(2)+section.count(3)>=2
                    and (last_check<0 or actions[last_check:end].count(1)>=8)):
                audit=continuity(reader,start,end)
                last_check=end
                item["audit"]=audit
                if audit["assessment"] not in ("continuing","unclear"):
                    level=2 if audit["evidence"]=="clear" else 1
                    item["route_level"]=max(item["route_level"],level)
        recent.append((end,words))
        yield item


BLIND = """Watch the last part of a robot walk. Without guessing its goal, identify
the room containing the CAMERA at the end, as opposed to a room just visible through
a door. Use distinctive objects. Compare the first and last images. An open
furnished activity zone can be a room even without a door. Use passage for a
corridor, foyer, landing or other circulation area. Focus on actual occupancy, not
just viewing through an opening. Use short concrete phrases, JSON only."""
CONTRAST = """Independently check an ordered indoor navigation instruction. The
previous pending phrase is a fallible estimate. A separate observer identified
the latest room without seeing the route. Decide if this is (a) the required
destination, (b) an intermediate area explicitly expected or consistent with the
current step, (c) an unrequested different activity room AFTER the prescribed
approach, or (d) ambiguous. Walking around furniture in the same open area is
compatible. A different furnished room committed to after the required final
approach is off_route even if the goal might be reachable from it. A room merely
visible through an opening, a hallway, or the absence of a distant target is
not enough. Cite the requirement in a short phrase. Output only JSON."""


def occupation_v7(reader,start,end,pending):
    a=reader.case["actions"]
    recent=[k+1 for k in range(start,end) if a[k]==1]
    ids=sorted(set([start, recent[-5]-1,recent[-3],end]))
    blind=reader.ask("place",BLIND,dict(current=end),ids,dict(
            objects={"type":"string"},camera_location={"type":"string"},
            area=enum("room","passage","uncertain"),entered=enum("yes","no","unclear")))
    audit=dict(blind=blind,views=ids)
    if blind["area"]!="room" or blind["entered"]!="yes":
        return 0,audit
    data=dict(original=reader.case["instruction"],prior_requirement=pending,
              scene=blind["camera_location"],visible_objects=blind["objects"])
    comparison=reader.ask("compare",CONTRAST,data,[end],dict(
            requirement={"type":"string"},
            position=enum("destination","on_route","off_route","ambiguous"),
            committed={"type":"boolean"}))
    audit["comparison"]=comparison
    if comparison["position"]=="off_route":
        return (2 if comparison["committed"] else 1),audit
    return 0,audit


MATCH = """Perform literal semantic matching of an observed place to a navigation
instruction. The observation was independently made after a sustained approach and
entry. Extract the destination type from the ORIGINAL words only. Do not invent
additional connecting rooms or steps. Decide whether the observed room is the
destination, explicitly required somewhere on the way (including named furniture
within it), an unmentioned different activity room, or indeterminate. Rooms are
not interchangeable just because they connect to each other. A hallway, doorway,
foyer or unnamed 'next room' is not a specific final room type. If the instruction
names a final object, check if it normally belongs in the observed room before
claiming incompatibility. Never infer a navigation error from object absence alone.
Return short phrases and JSON only."""


def match_room(reader,blind):
    data=dict(instruction=reader.case["instruction"],observed_room=blind["camera_location"],
              positive_visual_evidence=blind["objects"])
    return reader.ask("relation",MATCH,data,[],
            dict(destination={"type":"string"},required_room={"type":"boolean"},
                 relation=enum("destination","intermediate","different_room","indeterminate")))


def occupation(reader,start,end):
    a=reader.case["actions"]
    recent=[k+1 for k in range(start,end) if a[k]==1]
    ids=sorted(set([start, recent[-5]-1,recent[-3],end]))
    blind=reader.ask("place",BLIND,dict(current=end),ids,dict(
            objects={"type":"string"},camera_location={"type":"string"},
            area=enum("room","passage","uncertain"),entered=enum("yes","no","unclear")))
    audit=dict(blind=blind,views=ids)
    if blind["area"]!="room" or blind["entered"]!="yes":
        return 0,audit
    comparison=match_room(reader,blind)
    audit["comparison"]=comparison
    if comparison["relation"]=="different_room":
        return (2 if comparison["required_room"] else 1),audit
    return 0,audit


def check_room(reader, version, check_point=False):
    recent=[]
    last_check=-1
    actions=reader.case["actions"]
    for item in v4(reader,check_point):
        words=terms(item["read"]["next_requirement"])
        related=[(i,req) for i,old,req in recent[-4:] if repeated(words,old)]
        end=item["end"]
        if len(related)>=2 and not item["stop"] and item["route_level"]<2:
            start=related[0][0]
            section=actions[start:end]
            if (section.count(1)>=8 and section.count(2)+section.count(3)>=2
                    and (last_check<0 or actions[last_check:end].count(1)>=8)):
                if version>=9:
                    item["base_level"]=item["route_level"]
                if version==7:
                    level,audit=occupation_v7(reader,start,end,related[-1][1])
                else:
                    level,audit=occupation(reader,start,end)
                last_check=end
                item["audit"]=audit
                item["route_level"]=max(item["route_level"],level)
        recent.append((end,words,item["read"]["next_requirement"]))
        yield item


def v7(reader):
    yield from check_room(reader,7)


def v8(reader):
    yield from check_room(reader,8)


FINAL_ROOM = """Read only the original navigation instruction. Extract the exact
room or region name that is explicitly required at the destination. If an object
is named inside an explicitly required room, still extract that room. Do not
infer the room from an object. A generic 'next room', unknown space, isolated
object, route landmark or nonfinal room does not specify a room type. Use the
shortest verbatim room noun phrase, without article or preposition. Return
named_room only if the instruction names a particular room type, else generic."""


def target_room(reader):
    if not hasattr(reader,"room"):
        goal=reader.ask("target_room",FINAL_ROOM,dict(instruction=reader.case["instruction"]),[],
                        dict(span={"type":"string"},kind=enum("named_room","generic")))
        reader.room=goal
    return reader.room


def v9(reader, check_point=False):
    # Trigger only after a visually identified alternative room. The original
    # instruction alone decides whether the target room type was specified.
    for item in check_room(reader,9,check_point):
        compare=item.get("audit",{}).get("comparison")
        if compare and compare["relation"]=="different_room":
            goal=target_room(reader)
            item["target_room"]=goal
            span=goal["span"].casefold().strip()
            declared=(goal["kind"]=="named_room" and bool(span)
                      and span in reader.case["instruction"].casefold()
                      and span==compare["destination"].casefold().strip())
            item["route_level"]=max(item["base_level"],2 if declared else 1)
        yield item


DISTANCE = """Audit a proposed STOP. Check the FINAL required object or region
against the final view. A landmark occupying the near foreground, reaching the
camera's feet or immediately beside it can satisfy a 'by', 'at' or 'to' relation.
A room seen through a door is not entered. Identify the required landmark, then
classify its position relative to the camera: in immediate reach or already
inside the required region (here), beyond a doorway or gap (ahead), visible
evidence of another area (other), or insufficient evidence (unclear).
Require actual foreground or enclosure evidence for here. A matching color or
a possible item in the distance alone cannot justify it. Short JSON only."""


def with_proximity(reader, check_mismatch, check_point=False):
    for item in v9(reader,check_point):
        eligible=("outside","wrong_place") if check_mismatch else ("outside",)
        if item["stop"] and item["endpoint"]["position"] in eligible:
            check=reader.ask("proximity",DISTANCE,dict(instruction=reader.case["instruction"]),
                [item["end"]],dict(landmark={"type":"string"},evidence={"type":"string"},
                location=enum("here","ahead","other","unclear")))
            item["proximity"]=check
            if check["location"]=="here":
                item["stop_level"]=0
            elif check["location"]=="unclear":
                item["stop_level"]=1
        yield item


def v10(reader):
    yield from with_proximity(reader, False)


def v11(reader):
    yield from with_proximity(reader, True)


def v12(reader):
    yield from with_proximity(reader, True, True)


def v13(reader):
    reader.require_support=True
    yield from with_proximity(reader,True,True)


def approach_evidence(data,cue):
    # A small English-only precision check. Weak evidence leaves the initial
    # observation unchanged. It cannot itself introduce a new alarm.
    tokens=terms(cue) & terms(data["original"])
    tokens-=set("area place side way point left right end".split())
    both=tokens & terms(data["a"]) & terms(data["b"])
    a,b=data["a"].casefold(),data["b"].casefold()
    toward=bool(re.search(r"\b(approach(?:ing|es)?|towards?|nearing|closer to)\b",a))
    negative=bool(re.search(r"\b(away from|not (yet )?visible|no longer|out of view|"
                            r"passed through|past the|turned (?:to the )?(?:left|right))\b",a+" "+b))
    return dict(shared=sorted(both),toward=toward,negative=negative,
                accept=bool(both) and toward and not negative)


FINAL_GOAL="""Extract the last required spatial goal of the original walk. Give
a short exact quote from the instruction describing the FINAL destination, including
its required spatial relation. Exclude stairs, rooms or other landmarks used only
on the approach. If no unique target is expressed use an empty string. JSON only."""


def v14(reader):
    reader.require_grounding=True
    for item in v13(reader):
        near=item.get("proximity",{})
        if near.get("location")=="here":
            instruction=reader.case["instruction"]
            goal=reader.ask("final_goal",FINAL_GOAL,dict(instruction=instruction),[],
                            dict(final_span={"type":"string"}))
            span=goal["final_span"].casefold().strip(" .")
            landmark=terms(near["landmark"])
            matched=bool(landmark and span in instruction.casefold() and landmark<=terms(span))
            item["final_check"]=dict(**goal,matched=matched)
            if not matched:
                # Do not cancel an independent endpoint alarm on the basis of
                # proximity to an intermediate landmark.
                item["stop_level"]=2
        yield item


# The frozen trials only share identical requests from a parent. For a new
# independent run use a fresh output label and leave reuse disabled.
def parents(version):
    idx=int(version[1:])
    if idx>=14:
        return dict.fromkeys(('movement','endpoint','place','relation','target_room','proximity','milestone','support'),'v13')
    if idx>=13:
        return dict.fromkeys(('movement','endpoint','place','relation','target_room','proximity','milestone'),'v12')
    if idx>=12:
        return dict.fromkeys(('movement','endpoint','place','relation','target_room','proximity'),'v11')
    if idx>=11:
        return dict.fromkeys(('movement','endpoint','place','relation','target_room','proximity'),'v10')
    if idx>=10:
        return dict.fromkeys(('movement','endpoint','place','relation','target_room'),'v9')
    return {job: "v"+str(parent) for job,parent in
            [('movement',3),('endpoint',4),('place',7),('relation',8)] if parent<idx}


def run(version,group,fn,label,reuse):
    rows=json.loads((OUT/"inputs.json").read_bytes())
    selected=rows[:8] if group=="dev" else rows[8:]
    if group=="check":
        selected=json.loads((OUT/"check_inputs.json").read_bytes())
    assert len(selected)==len({c["key"] for c in selected})
    assert label and label.replace("_","").replace("-","").isalnum()
    folder=OUT/label/group
    folder.mkdir(parents=True,exist_ok=True)
    urls=json.loads((OUT/"ports.json").read_bytes())
    assert set(urls)=={"4","6"}
    source=Path(__file__).read_bytes()
    snapshot=folder/"runner.py"
    if snapshot.exists():
        assert source==snapshot.read_bytes()
    else:
        snapshot.write_bytes(source)
    write(folder/"manifest.json",dict(version=version,group=group,model=MODEL,started=now(),
            sha256=hashlib.sha256(source).hexdigest(),cases=[c["key"] for c in selected]))
    todo=queue.Queue()
    for case in selected:
        if not (folder/(case["key"]+".json")).exists():
            todo.put(case)

    def worker(card):
        while True:
            try:
                case=todo.get_nowait()
            except queue.Empty:
                return
            name=case["key"]
            print(f"{now()} start {name} {card}",flush=True)
            reader=Reader(card,urls[card],case,folder/(name+".jsonl"),parents(version) if reuse else {})
            windows=[]
            start=time.monotonic()
            try:
                for row in fn(reader):
                    assert row["end"]==reader.end
                    log(reader.log,dict(window=row))
                    windows.append(row)
                assert windows and windows[-1]["stop"] and windows[-1]["end"]==len(case["actions"])-1
                assert all(a["end"]<b["end"] for a,b in zip(windows,windows[1:]))
                result=dict(key=name,version=version,group=group,gpu=card,windows=windows,
                            elapsed=time.monotonic()-start,calls=reader.calls,cached=reader.cached,ended=now())
                for label,limit in (("strict",2),("broad",1)):
                    result[label]=next((r["end"] for r in windows if max(r["route_level"],r["stop_level"])>=limit),None)
                write(folder/(name+".json"),result)
                print(f"{now()} done {name} {reader.calls} {result['strict']} {result['broad']}",flush=True)
            except Exception:
                log(reader.log,dict(traceback=traceback.format_exc()))
                traceback.print_exc()

    with cf.ThreadPoolExecutor(4) as pool:
        jobs=[pool.submit(worker,card) for _ in range(2) for card in ("4","6")]
        for j in jobs:
            j.result()
    missing=[c["key"] for c in selected if not (folder/(c["key"]+".json")).exists()]
    print(now(),"finished; missing",missing,flush=True)
    if missing:
        raise SystemExit(1)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("version",choices=["v"+str(i) for i in range(3,15)])
    ap.add_argument("group",choices=["dev","holdout","check"])
    ap.add_argument("--label",required=True,help="Use a new output folder for fresh runs")
    ap.add_argument("--reuse",action="store_true",help="Reuse matching parent requests")
    args=ap.parse_args()
    run(args.version,args.group,globals()[args.version],args.label,args.reuse)

