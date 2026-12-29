"""Reduce a causal M192 history to a revisable cursor and a testable handoff."""
from core.evo_recovery.memory import uniform
from core.evo_recovery.m192_memory import history, junctions
from core.evo_recovery.structured import obj, INT, TEXT

REVIEW = """You check a paused indoor navigation expert using only the original instruction,
its ordered clauses, a few front views and recorded actions. Later views are more recent.
F tries 25 cm, L/R turn 15 degrees. An attempted move may be blocked.
The last image is the current view. Earlier notes can be wrong. A goal is complete only
if the required transition is supported, not just visible. Check repeated landmarks,
side, ordinal and destination. Turning to look is not choosing a branch. A wrong branch
or backtracking can undo progress. Reconsider the cursor against the images.

Read the views in time order. Return a compact JSON object.
evidence: displayed frame ID showing the strongest cue.
fact: concrete observed mismatch or consistency, under 16 words.
intent: KEEP for insufficient evidence, plausible route, self-correction or a reasonable
stop within a few walking steps. If STOP is pending it has NOT happened. Veto it only
with positive evidence that walking remains. Otherwise specify the next needed motion
as F forward, L left, R right, U turn around, S stop here. No guessed shortcut.
After external motion update from the last camera. KEEP then means uncertain.
count: number of identical immediate steps to orient or approach before looking again,
1 to 4 for F/L/R. U is a half turn. Do not walk the rest of the route.
next: one-based index of the FIRST unfinished original clause. Correct bad claims,
including a missed earlier clause. The final stopping requirement remains due.
lead: one short executable English command anchored to the current view. Repair the
approach and finish clause next. All clauses AFTER next are appended verbatim by code;
never repeat them in lead. If next is the final clause include its exact stopping condition.
test: one short, visually verifiable event marking the next required progress in the
original instruction, such as entering a particular exit, crossing a threshold or stopping
by a particular object. State an event and its landmark rather than a predicted turn.
After external actions preserve the test set at the alarm. Do not add explanations."""
SCHEMA = obj(evidence=INT, fact=TEXT, intent=dict(type='string',enum=['KEEP','F','L','R','U','S']),
             count=INT, next=INT, lead=TEXT, test=TEXT)

JUDGE = """Check one event, fixed before any correction. The images are chronological.
Only actual moves are listed. F is an attempt, L/R turn in place. The image at handback
is the last view before the expert acts. Use the first frame that clearly verifies the
event. A visible doorway is not a crossing. Judge only this event in the shown window.
Return done with the confirming frame if the required change actually took place.
A stop requires an actual S in the correct place. Return conflict with a frame only
for positive evidence of a contradictory choice or a wrong stop. Return unknown if
not established, ambiguous, cut off, or already satisfied at the initial view.
Cite a displayed frame and one observation in under 15 words."""
JUDGE_SCHEMA = obj(outcome=dict(type='string',enum=['done','conflict','unknown']),frame=INT,cue=TEXT)


def letters(actions):
    return ''.join(x[0].upper() for x in actions)


def context(memory, frame, actions, first=None):
    """The stable cursor may decrease. Off/unclear reviews never advance it."""
    hist, progress = history(memory), memory['progress']
    if not hist or len(actions)!=frame or hist[-1]['end']>frame:
        raise ValueError('Noncausal monitor snapshot')
    proof=[]
    for row in hist:
        if not row['stop'] and row['verdict']=='ok':
            proof=row['proof']
        elif not row['stop']:
            proof=proof[:len(row['proof'])]
    last=hist[-1]
    at=max((v['at'] for v in junctions(memory) if v['at']<=frame),default=None)
    since=last['end']
    ids=[frame, since]
    if frame>since:
        ids.append(max(since,frame-2))
    ids.extend([at,*proof[-1:],last['start'],hist[-2]['start'] if len(hist)>1 else 0])
    ids.extend(r['evidence'] for r in reversed(hist[-2:]) if r.get('evidence') is not None)
    ids=list(dict.fromkeys(i for i in ids if i is not None))[:8]
    for i in uniform([i for i in range(frame+1) if i not in ids],8-len(ids)):
        ids.append(i)
    if not ids or min(ids)<0 or max(ids)>frame: raise ValueError('Invalid frame')
    ids.sort()
    notes=[dict(frame=r['evidence'],fact=r['fact']) for r in hist[-2:]
           if r['fact'] and r['evidence'] in ids]
    data=dict(clauses=progress['goals'],completed_hint=len(proof),last_choice_view=at,
              notes=notes,stop_pending=bool(last['stop'] and frame==since),
              between_views=[letters(actions[a:b]) for a,b in zip(ids,ids[1:])])
    if first is not None:
        data.update(fixed_test=first['test'],external=letters(actions[since:]))
    return ids,data


def assess(ask,trace,memory,actions,first=None):
    ids,data=context(memory,trace.frame,actions,first)
    row=ask(trace,'reentry',ids,data,REVIEW,schema=SCHEMA,fixed_spacing=True)['answer']
    clauses=data['clauses']
    k=row['next']
    if (row['intent']=='KEEP' or row['evidence'] not in ids or not 1<=k<=len(clauses)
            or not row['lead'].strip() or not row['test'].strip()):
        return None
    lead=row['lead'].strip()
    if lead[-1] not in '.!?': lead+='.'
    text=' '.join([lead]+clauses[k:])
    return dict(intent=row['intent'], count=max(1,min(4,row['count'])), text=text, next=k,
                test=first['test'] if first else row['test'].strip(),evidence=row['evidence'],
                frame=trace.frame, views=ids, fact=row['fact'])


def compatible(intent,plan):
    first=letters(plan['actions'][:1])
    return first in ('L','R') if intent=='U' else first==intent


def correction(draft, allowance):
    intent=draft['intent']
    if intent=='S' or allowance<=0: return []
    if intent=='U': return ['left']*min(12,allowance)
    return [{'F':'forward','L':'left','R':'right'}[intent]]*min(draft['count'],allowance)


def verify(ask, trace, instruction, first, handback, actions):
    """Inspect only the executed local fragment. Assign credit in code after the verdict."""
    t=first['frame']
    end=min(len(actions),handback+16)
    ids=sorted({t,handback,end,first['evidence']})
    others=[i for i in range(t+1,end) if i not in ids]
    ids=sorted(ids+uniform(others,8-len(ids)))
    data=dict(instruction=instruction, event=first['test'],start=t,handback=handback,
              actions_after_start=letters(actions[t:end]))
    row=ask(trace,'verify',ids,data,JUDGE,schema=JUDGE_SCHEMA,fixed_spacing=True)['answer']
    at=row['frame']
    label=row['outcome']
    if at not in ids or at<=t: label='unknown'
    elif label=='done': label='external' if at<=handback else 'expert'
    return dict(label=label,frame=at,views=ids,cue=row['cue'])
