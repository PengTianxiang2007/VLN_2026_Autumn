"""Historical navigation questions verbatim. No imports of the older vision or rule stack."""
STAGE = """An indoor robot has walked part or all of a route. You are given the original instruction and ordered front camera views from start to its current position. Judge actual motion through the visible rooms in sequence; later parts of the instruction may still be ahead. Allow small alignment turns. Select the best description now:
A. On the intended route, still more than three metres of walking to go to the final goal.
B. At the destination or within three metres of it, even if slightly past it or turned away.
C. Went into the wrong branch or room, reversed incorrectly, or got stuck.
D. Passed a required turn or the final destination and kept moving away.
Return exactly one letter: A, B, C or D."""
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
NEIGHBORHOOD = """Review the last approach to a proposed indoor stopping point.
The images are chronological first-person views. The task allows normal stopping
tolerance up to about three metres of walkable distance. A forward command F is
at most 0.25 m and can be blocked. L and R turn 15 degrees. Use apparent size
change, floor space, furniture and door frames for scale. Compare the remaining
approach to the camera's recent visible translation. An object filling one edge
or just behind may be close. A distinct required room beyond another room, a wall
in the way, or a target still across a large room is different. Do not turn
absence into a positive mismatch. An approach to the wrong object of a repeated
type is not arrival. Judge distance to a walkable location consistent with the
final requirement, not distance to the centre of a piece of furniture.
Return JSON: goal is a short verbatim quote of the last requirement, cue is one
visible fact about the intervening space. assessment is "nearby" if evidence
places this camera within a few ordinary steps of the correct stopping area,
"substantial" if it would still take more than the tolerance to approach,
"incompatible" for a positively identified different location or approach, or
"uncertain" when the remaining walk is ambiguous. Keep each answer concise."""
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
V4_STOP = """The robot proposes STOP now. Judge spatial completion from the LAST view.
The route text defines the final landmark and required relation to it. Judge the
actual position of the camera, not the fact that it was walking toward something.
For 'to' or 'by', the local area of the landmark is enough, physical contact is
not required. In the destination room or close by the object on the same side
of the threshold is arrived. If a clearly required doorway or substantial open
floor remains to be crossed choose outside. An incompatible room or a visible
overshoot is wrong_place. Use unclear if the image cannot establish where it
is. Describe only visible evidence in at most 14 words. Output only JSON."""
DISTANCE = """Audit a proposed STOP. Check the FINAL required object or region
against the final view. A landmark occupying the near foreground, reaching the
camera's feet or immediately beside it can satisfy a 'by', 'at' or 'to' relation.
A room seen through a door is not entered. Identify the required landmark, then
classify its position relative to the camera: in immediate reach or already
inside the required region (here), beyond a doorway or gap (ahead), visible
evidence of another area (other), or insufficient evidence (unclear).
Require actual foreground or enclosure evidence for here. A matching color or
a possible item in the distance alone cannot justify it. Short JSON only."""
