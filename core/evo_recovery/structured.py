"""M15: one grounded update for a chronological, episode-local memory."""
import re

from .simple import checkpoints, route_views

VERSION = 'M15'

SYSTEM = """Supervise an indoor navigation expert. Return a single compact JSON update.
Read the original instruction in order. Images are chronological front views with absolute frame IDs. F=forward attempt, L/R=turn. Actions alone do not prove movement.
On the first review split the numbered words into ordered navigation goals. cuts lists the last word number of each goal, including the final word. Keep qualifiers and references attached. Separate the final stopping condition. Later, cuts=[] and use the fixed goals.
proof is cumulative: one frame ID per COMPLETED leading goal, never longer than the goal list. Keep the earliest support for each goal. Carry over old proofs unless contradicted. Append only for NEW goals. If corrected, shorten proof. When you arrive include the travel goals and final stop goal. A doorway in view does not mean it has been crossed.
Look specifically for actual choices in this interval: e.g. enter a side door vs continue, two exits at a junction, different ways around a landmark. Record each real choice even when correct. Do not repeat a prior fork unless resolving it. Use an empty list on a single path. at = frame showing the choice, exits = short distinct direction+landmark labels, choice = ONE-based index actually taken, via = later frame showing that choice. If unresolved set choice=0, via=0. Never invent an alternative. A turn is not itself a fork.
Prior notes can be wrong. Check them against images. fact = in under 16 words, state the observed progress or concrete mismatch with the current goal. evidence = frame ID supporting this observation.
In transit compare observed progress to the required branch, landmark order and direction. Mark off for entering a conflicting branch, missing a required turn, reversing, repeating the same approach without progress or overshooting. An intended turn may still be ahead. Do not infer a wrong choice from orientation alone.
At proposed STOP independently verify the correct final room, landmark instance and side. If a required traversal still lies ahead or the agent passed the stopping area and left, mark off. Accept a few steps of error. Merely seeing the destination from a distance does not mean arrival.
verdict = ok, unclear (insufficient evidence) or off. Use only supplied frame IDs for new evidence."""

def obj(**fields):
    return dict(type='object', properties=fields, required=list(fields), additionalProperties=False)


def array(items):
    return dict(type='array', items=items)


INT = dict(type='integer')
TEXT = dict(type='string')
SCHEMA = obj(cuts=array(INT), proof=array(INT),
             forks=array(obj(at=INT, exits=array(TEXT), choice=INT, via=INT)),
             fact=TEXT, evidence=INT, verdict=dict(enum=['ok', 'unclear', 'off']))


def split_goals(text, cuts):
    """Cut at word boundaries only. Never drop or paraphrase an instruction span."""
    words = list(re.finditer(r'\S+', text))
    ends = sorted({words[n-1].end() for n in cuts if 0 < n < len(words)} | {len(text)})
    return [text[a:b].strip() for a, b in zip([0]+ends, ends)]


def new_memory(instruction):
    return dict(temporal=[], spatial=[], progress=dict(instruction=instruction, goals=[], proof=[]))


def review_input(memory, actions, start, end, stop, read=True):
    p = memory['progress']
    text = p['instruction']
    data = dict(instruction=text, start=start, end=end, proposed_stop=stop,
                executed=''.join('SFLR'[a] for a in actions[start:end]))
    if not p['goals']:
        data['words'] = ' '.join(f'{i}:{w}' for i,w in enumerate(text.split(), 1))
    else:
        data['goals'] = p['goals']
        data['goal_count'] = len(p['goals'])
    if not read or not memory['temporal']:
        return route_views(actions, end), data

    last = memory['temporal'][-1]
    fork = memory['spatial'][-1] if memory['spatial'] else None
    data['prior'] = dict(last_fact=last['fact'], evidence=last['evidence'],
                         latest_fork=fork, proof=p['proof'], current=p['current'])
    # Keep the last choice and last grounded goal visible, then cover the new interval.
    ids = {0, start, end, *p['proof'][-1:]}
    if fork:
        ids.add(fork['at'])
        if fork['choice']:
            ids.add(fork['via'])
    slots = 8 - len(ids)
    begin = 0 if stop else start
    ids.update(begin+round((end-begin)*i/(slots+1)) for i in range(1,slots+1))
    return sorted(ids), data


def update(memory, frames, data, answer, executed):
    """Only cite displayed frames or carry forward an unchanged earlier proof."""
    p = memory['progress']
    if not p['goals']:
        p['goals'] = split_goals(p['instruction'], answer['cuts'])
    prior = p['proof']
    proof = []
    errors = []
    for i, t in enumerate(answer['proof']):
        if i >= len(p['goals']):
            errors.append('extra_proof')
            break
        if ((proof and t < proof[-1])
                or (t not in frames and prior[i:i+1] != [t])):
            errors.append('invalid_proof')
            proof = prior
            break
        proof.append(t)
    p['proof'] = proof
    p['current'] = len(proof)+1 if len(proof)<len(p['goals']) else None

    changes = []
    forks = memory['spatial']
    for f in answer['forks']:
        at, via, choice = f['at'], f['via'], f['choice']
        if at not in frames or len({x.strip() for x in f['exits'] if x.strip()}) < 2:
            errors.append('invalid_fork')
            continue
        # A turn can reveal a branch but cannot, by itself, enter it.
        if not (1 <= choice <= len(f['exits']) and via in frames and via > at
                and 1 in executed[at:via]):
            if choice:
                errors.append('unverified_choice')
            f = dict(f, choice=0, via=0)
        existing = next((i for i,x in enumerate(forks) if x['at']==at), None)
        if existing is None:
            forks.append(f)
        else:
            forks[existing] = f
        changes.append(f)
    supported = answer['evidence'] in frames
    if not supported:
        errors.append('invalid_evidence')
    verdict = answer['verdict'] if supported else 'unclear'
    # As in M13-simple, allow a transient mismatch to resolve before alarming.
    previous = memory['temporal'][-1]['verdict'] if memory['temporal'] else None
    alarm = verdict == 'off' and (data['proposed_stop'] or previous == 'off')
    row = dict(start=data['start'], end=data['end'], stop=data['proposed_stop'],
               executed=data['executed'], views=frames, proof=proof, forks=changes,
               fact=answer['fact'] if supported else '', evidence=answer['evidence'] if supported else None,
               verdict=verdict, alarm=alarm, errors=errors,
               reason=('stop' if data['proposed_stop'] else 'route') if alarm else None)
    p['observation'] = dict(frame=row['evidence'], fact=row['fact'])
    memory['temporal'].append(row)
    return row


def monitor(memory, actions, ask, *, read=True):
    if memory['temporal']:
        raise ValueError('Start a fresh memory for every recording')
    for start, end, stop in checkpoints(actions):
        frames, data = review_input(memory, actions, start, end, stop, read)
        answer = ask(frames, data)
        yield update(memory, frames, data, answer, actions[:end])
