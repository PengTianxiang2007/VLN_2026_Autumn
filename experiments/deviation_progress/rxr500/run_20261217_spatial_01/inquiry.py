"""One optional spatial question in motion and one at an ambiguous STOP."""
import hashlib,json
from itertools import groupby

SYSTEM="""You are verifying a first-person indoor navigation trace. Read the original instruction in order. The images are front views up to the current frame only. Use the approach and turns to distinguish similar doors, rooms and object instances. The memory is a fallible index. A node is a local viewpoint, not a room, and an action is an attempt, not a distance. Give priority to visible evidence. Do not require seeing a side object after passing it. """
MOTION="""The robot has NOT proposed stopping. Can its current path still correspond to the intended route prefix? A temporary turn, looking around and requirements still ahead are normal. Answer No only for a clear missed transition, wrong branch, unrequested return, or continuing past the destination. Answer Yes if still plausible or ambiguous. Answer Yes or No only."""
END="""The robot now proposes stopping. Compare the current place with the intended endpoint. Verify the last required transition, which doorway was crossed, and the side or landmark at which to wait. Being close (within roughly three metres walking distance) counts even if slightly past or facing away. A matching object beyond another room, at a different instance, or still a substantial walk away is insufficient. Based on the sequence, would you accept its current position as the instructed endpoint? Answer Yes or No only."""


class Gate:
    def __init__(self):
        self.earlier=False
        self.motion=False

    def due(self,r):
        # Keep the baseline's first alarm as a causal cut, even for ablations.
        closed=self.earlier
        self.earlier |= r['alarm']
        if closed or r['stalled'] or r['traversals']<1:return False
        if r['stop']:
            return (r['alarm'] or r['goal_left'] or r['revisit'] or
                    (r['position'] in ('outside','wrong_place') and
                     (r['b'] or r['proposal'] in ('short','elsewhere') or r['g']>=-1)))
        if self.motion or r['alarm']:return False
        if (r['revisit'] or (r['advanced']>=1 and
               (r['b']>0 or r['raw']==2 or (r['seg']>=2 and r['goal_left'])))):
            self.motion=True
            return True
        return False


def query(r,visits,clauses,actions,variant):
    t=r['t']
    assert len(actions)==t
    if variant in ('spatial','refute','path'):
        frames=r['frames']
        rows={v['frame']:v for v in visits if v['frame']<=t}
        hints=[]
        start=0
        last_advance=0
        for f in frames:
            v=rows.get(f)
            moves=' '.join('FLR'[code-1]+str(len(list(run))) for code,run in groupby(actions[start:f]))
            ref=f"P{v['place_id']} / visit {v['visit_id']}" if v else 'turn boundary'
            if v and variant=='path':
                ref+=f" / {v['advanced']-last_advance} visually supported advances since last indexed view"
                last_advance=v['advanced']
            hints.append(f"{f}: {ref}, {moves or 'start'}")
            start=f
        text='Memory in time order (moves since previous view, F forward L left R right):\n'+'\n'.join(hints)
        if r['revisit_frames']:
            a,b=r['revisit_frames']
            text+=f'\nViews {a} and {b} may show the same place. Check whether the return was requested.'
        if r['past_goal'] is not None and r['past_goal'] in frames:
            text+='\nA possible goal landmark was mentioned at frame '+str(r['past_goal'])+'. Check its identity.'
        text+='\nProgress anchor at frame '+str(r['anchor'])+'. Tentative active requirement: '+clauses[r['active']]['span']
    elif variant in ('uniform','refute_uniform'):
        n=len(r["frames"])
        frames=[round(t*j/(n-1)) for j in range(n)] if n>1 else [t]
        text='Views are sampled uniformly through frame '+str(t)+'.'
    else:
        raise ValueError(variant)
    assert 0<=min(frames)<=max(frames)==t and frames==sorted(set(frames)) and len(frames)<=8
    task=END if r['stop'] else MOTION
    if variant.startswith('refute'):
        task=REFUTE_END if r['stop'] else REFUTE_MOTION
        text+='\nLast part of the original route: '+clauses[-1]['span']
    if variant=='path':
        task=PATH_STOP if r['stop'] else PATH_MOTION
        text+='\nEvidence about the active requirement: '+r['state']+'. The robot may be further along.'
        text+='\nFinal original requirement: '+clauses[-1]['span']
    return frames,SYSTEM+task,text


def request_hash(text,frames,prompt,context):
    return hashlib.sha256(json.dumps([text,frames,prompt,context]).encode()).hexdigest()

# The reverse question requires observable counter-evidence, in particular
# when the final object is just out of view. Positive logits mean deviation
# in both prompt families after converting the answer polarity.
REFUTE_MOTION = """The agent is still moving. Is there POSITIVE evidence it has committed to a wrong path? Use progress only as a hypothesis. Compare views around the last decision against the original order, not the preferred appearance of a destination. Yes requires an incompatible branch, clearly missing a required turn, backtracking without reason, or moving on well beyond the goal. Answer No for a pending step, a plausible approach, just looking around, or uncertainty. Reply Yes or No only."""
REFUTE_END = """The agent proposes to stop now. Would a human definitely have to walk substantially farther (over about three metres along a walkable path) to reach the specified stop? First identify the FINAL relation in the original instruction and compare it against the current place and the preceding doorway and approach. Yes requires a clearly wrong location, still needing another room or a long walk, or passing well beyond it. Say No if at a plausible stop, merely a few steps short, facing away, or uncertain. A missing object in the final view is NOT evidence on its own. Reply Yes or No only."""

PATH_MOTION="""Use acts of travel and the actual openings visible before and after the last turn. The robot has not stopped. Is its choice of corridor, branch and direction still consistent with getting to the next instruction landmark without undoing a wrong transition? Looking around and pending steps are acceptable. Answer Yes if compatible or ambiguous. Answer No for a missed passage or unrequested return supported by the views. Reply Yes or No only."""
PATH_STOP="""The agent proposes to STOP. Would you count its position as a successful finish? Identify the destination from the original instruction, not just from a single familiar object. Compare the path of approach, the final entrance or turn and the current surroundings with that destination. A few normal steps (roughly three metres) before or beyond the exact point, in the same immediate area, counts. It can face away. The wrong room or branch, another similar object, or having substantial travel left does not count. Reply Yes for close enough, No for a wrong or distant place. Reply Yes or No only."""
