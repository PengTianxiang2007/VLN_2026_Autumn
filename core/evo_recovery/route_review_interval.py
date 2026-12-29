"""One joint review per segment. Resolve a possible shortfall at STOP."""
import json
from functools import partial

from . import simple, structured, route_review, route_review_stop

BASE = 'M190'  # same memory, original M39 endpoint
VERSION = 'M192'
BINARY_END = ('M181', 'M190')
WITH_CONFLICT_CHECK = ('M189', 'M191')
VERSIONS = BINARY_END + WITH_CONFLICT_CHECK + ('M192',)
FIXED_SPACING = True

SEGMENT = """You receive the original navigation instruction, the completed
part at the start of this segment, then front images in chronological order.
The first image shows where this segment starts, the last where it ends.
Using the prior progress and the actual changes in the images, decide whether
the actions taken complied with the instruction, in order.
If the robot went off route use OFF_ROUTE. If it stayed on route use ON_ROUTE.
Do not include a requirement just because it is visible or could be done next.
Do not guess a final stopping decision. An unresolved turn can still be ahead.
F is a forward attempt. L and R turn left and right. Prior claims can be wrong.
Record one observable transition in fact (under 14 words) with its frame ID in evidence.
Record actual junctions or choices of entrances in forks. For each include the frame at,
distinct exits with direction and landmark, one-based choice actually taken and a later
frame via showing that move. Use 0 for both choice and via if unresolved. Do not invent
alternatives or repeat a prior choice. A turn alone is not a junction. Often forks is empty.
proof holds the ordered frame IDs of the completed leading goals, one per goal. Carry over
old proof unless contradicted. Only cite displayed frames for new observations."""

STAGE = """An indoor robot has walked part or all of a route. You are given the original instruction and ordered front camera views from start to its current position. Judge actual motion through the visible rooms in sequence; later parts of the instruction may still be ahead. Allow small alignment turns. Select the best description now:
A. On the intended route, still more than three metres of walking to go to the final goal.
B. At the destination or within three metres of it, even if slightly past it or turned away.
C. Went into the wrong branch or room, reversed incorrectly, or got stuck.
D. Passed a required turn or the final destination and kept moving away.
Return exactly one letter: A, B, C or D."""


def followup_schema(goal_count):
    fields = structured.SCHEMA['properties']
    return structured.obj(
        verdict=dict(type='string', enum=['ON_ROUTE', 'OFF_ROUTE']),
        fact=fields['fact'], evidence=fields['evidence'], forks=fields['forks'],
        proof=dict(fields['proof'], maxItems=goal_count))


def review_input(memory, actions, start, end, *, repeat_text=False):
    """Keep the original goals, latest observation, branch and cited progress available."""
    progress = memory['progress']
    goals, proof = progress['goals'], progress['proof']
    prior = dict(last_fact=memory['temporal'][-1]['fact'],
                 latest_fork=memory['spatial'][-1] if memory['spatial'] else None,
                 proof=proof)
    data = dict(instruction=progress['instruction'])
    if repeat_text:
        data['completed'] = ' '.join(goals[:len(proof)])
    data.update(start=start, end=end, executed=''.join('SFLR'[a] for a in actions[start:end]),
                goals=goals, prior=prior)
    frames = sorted({start + round((end-start)*i/7) for i in range(8)})
    return frames, data


def input_for(version):
    # One proof per completed leading goal suffices to recover its original text.
    if version in ('M181', 'M189'):
        return partial(review_input, repeat_text=True)
    return review_input


def reader(port, folder, log, first=None):
    from .structured_replay import qwen
    initial = first or qwen(port, folder, log)
    follow = None

    def read(ids, data):
        nonlocal follow
        if 'words' in data:
            return initial(ids, data)
        if follow is None:
            follow = qwen(port, folder, log, system=SEGMENT, schema=followup_schema(len(data['goals'])),
                          fixed_spacing=FIXED_SPACING)
        return follow(ids, data)
    return read


def finish(memory, actions, start, end, *, log, whole, stage, approach):
    """Only a possible shortfall on the correct route requires a second view."""
    p = memory['progress']
    instruction = p['instruction']
    earlier = actions[:end]
    parts = []

    def ask(query, ids, text):
        record = query(ids, text)
        if record['frames'] != ids or record['data'] != text:
            raise ValueError('STOP evidence does not match the current prefix')
        parts.append(record)
        return record['answer']

    if whole is not None and memory['temporal'][-1]['verdict'] == 'off':
        ids = route_review.stop_views(earlier, start, end)
        decision = ask(whole, ids, f'Instruction: {instruction}\nProposed STOP at frame {end}.')
        result = dict(whole=decision, verdict={'No':'off', 'Yes':'ok'}[decision])
    else:
        ids = simple.route_views(earlier, end)
        label = ask(stage, ids, 'Navigation instruction: ' + instruction)
        if label == 'A':
            recent, question = route_review_stop.approach(instruction, earlier)
            answer = ask(approach, recent, question)
            result = dict(stage=label, approach_views=recent, **answer,
                          verdict=route_review_stop.VERDICTS[answer['assessment']])
        else:
            result = dict(stage=label, verdict={'B':'ok', 'C':'off', 'D':'off'}[label])
    print(json.dumps(dict(frames=ids, parts=parts), ensure_ascii=False), file=log, flush=True)
    # All views may be used to assess the current position. Do not replay old actions
    # or certify any earlier subgoal from a STOP opinion alone.
    data = dict(start=start, end=end, proposed_stop=True,
                executed=''.join('SFLR'[a] for a in earlier[start:end]))
    opinion = dict(proof=p['proof'], forks=[], verdict=result['verdict'],
                   fact=result.get('cue',''), evidence=end)
    previous = p['observation']
    row = structured.update(memory, ids, data, opinion, earlier)
    row['requests'] = len(parts)
    if 'approach_views' in result:
        row['approach_views'] = result['approach_views']
    else:
        p['observation'] = previous
    p['arrival'] = dict(frame=end, views=ids, **result)
    return row


def judge(port, folder, log, version=VERSION):
    from .structured_replay import prediction
    whole = None
    if version in WITH_CONFLICT_CHECK:
        whole = prediction(port, folder, simple.WHOLE, labels={9175:'Yes', 2665:'No'})
    return partial(finish, log=log,
        whole=whole,
        stage=prediction(port, folder, STAGE, labels={32:'A', 33:'B', 34:'C', 35:'D'}),
        approach=prediction(port, folder, route_review_stop.SYSTEM, schema=route_review_stop.SCHEMA))


def monitor(memory, actions, read, judge_stop, *, prepare=review_input):
    if memory['temporal']:
        raise ValueError('Start a fresh memory for every recording')
    for s, t, stop in simple.checkpoints(actions):
        if not memory['temporal']:
            ids, data = structured.review_input(memory, actions[:t], s, t, stop)
            row = structured.update(memory, ids, data, read(ids, data), actions[:t])
            if stop:
                memory['progress']['arrival'] = dict(frame=t, verdict=row['verdict'], views=ids)
            yield row
        elif stop:
            yield judge_stop(memory, actions[:t], s, t)
        else:
            ids, data = prepare(memory, actions[:t], s, t)
            answer = read(ids, data)
            verdict = {'ON_ROUTE':'ok','OFF_ROUTE':'off'}[answer['verdict']]
            yield structured.update(memory, ids, dict(data, proposed_stop=False),
                                    dict(answer, verdict=verdict), actions[:t])
    # A recording can end between two reviews without ever proposing STOP.
    # Store that real segment only when the generator was consumed to the end.
    history = memory['temporal']
    offset = history[-1]['end'] if history else 0
    if (not history or not history[-1]['stop']) and offset < len(actions):
        memory['unreviewed'] = dict(start=offset, end=len(actions),
            executed=''.join('SFLR'[a] for a in actions[offset:]))
