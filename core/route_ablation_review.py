"""Offline, prefix-only checkpoint and terminal ablations; no simulator imports."""
import copy
import json
from pathlib import Path

from core.codex_client import CodexConfig, require_ready, save
from core.codex_serial_guard import BoundedSession
from core.codex_serial_config import DEFAULTS
from core.codex_deviation_review import FrameGapSampler, review_segment, review_terminal

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'outputs/offline_route_dataset/v001/run_20261118_01/dataset'


def uniform_frames(count, terminal):
    """Exactly K unique checkpoints; END is a separate, shared endpoint.

    Match the full sampler's five-frame availability delay. Future trajectory
    length is used only by this explicitly offline sampling control.
    """
    last = terminal - 6
    if count == 0:
        return []
    if last < 0 or count > last + 1:
        raise ValueError('Cannot place the matched number of available checkpoints')
    if count == 1:
        return [last // 2]
    return [round(i * last / (count - 1)) for i in range(count)]


def observations(episode):
    return [json.loads(line) for line in (DATA / 'inputs' / episode / 'observations.jsonl').read_text().splitlines()]


def node(number, identifier, frame, fronts, *, terminal=False):
    images = []
    for offset in ((0,) if terminal else (-2, 0, 2)):
        f = frame + offset
        label = 'F0' if offset == 0 else f'F{offset:+d}'
        if f < 0:
            images.append(dict(frame=f, label=label, missing=True))
        else:
            front = fronts[f]['native_front']
            images.append(dict(frame=f, label=label, path=front['image'], image_id=front['sha256']))
    return dict(id=identifier, candidate_id=f'C{number:02}:{identifier}:F{frame}', index=frame,
                ready_at_frame=frame if terminal else frame+5,
                emittedAt=frame if terminal else frame+5, images=images, terminal_node=terminal)


def session(directory, config=None):
    return BoundedSession(directory, config or CodexConfig(proxy_url='http://127.0.0.1:7892', timeout_seconds=300),
                          policy=dict(DEFAULTS))


def review_config(case):
    return CodexConfig(model=case.get('model', CodexConfig.model),
                       proxy_url='http://127.0.0.1:7892', timeout_seconds=300)


def run_uniform(case, full, directory):
    directory.mkdir(parents=True)
    fronts = observations(case['episode'])
    kept = [n for n in full['effective_nodes'] if not n.get('terminal_node') and n['id'] != 'END']
    frames = uniform_frames(len(kept), len(fronts)-1)
    nodes = [node(case['number'], f'U{i+1:02}', f, fronts) for i,f in enumerate(frames)]
    terminal = node(case['number'], 'END', len(fronts)-1, fronts, terminal=True)
    spec = dict(case_number=case['number'], episode_id=case['episode'], nodes=nodes,
                terminal_node=terminal, instruction_en=case['instruction'], deviation_review='codex_memory_v002')
    save(directory/'input.json', dict(spec, matched_retained_count=len(kept),
         sampling='offline_uniform_count_matched', max_frame_gap=full.get('max_frame_gap')))
    s = session(directory/'codex', review_config(case))
    active, reviews, progress = [], [], {}
    sampler = FrameGapSampler(DATA, case['episode'], full['max_frame_gap']) if 'max_frame_gap' in full else None
    ready = dict(type='object', additionalProperties=False, required=['ready'],
                 properties=dict(ready=dict(type='boolean', enum=[True])))
    for n in nodes:
        paths = [DATA/im['path'] for im in n['images'] if not im.get('missing')]
        refs = [f"{n['candidate_id']}/{im['label']} at F{im['frame']}" for im in n['images'] if not im.get('missing')]
        prompt = ('Record these chronologically supplied observations of the current checkpoint. '
                  'Checkpoint locations are fixed by the application; do not filter, replace, or deduplicate them. '
                  'Acknowledge with ready=true.\n' + '\n'.join(f'Attachment {i+1}: {r}' for i,r in enumerate(refs)))
        s.ask_checked(require_ready, prompt, paths, ready, label='observation_'+n['id'],
                      metadata=dict(current_frame=n['index'], available_at=n['ready_at_frame']))
        active.append(n)
        r = review_segment(s, active, active, case['instruction'], progress, sampler=sampler)
        reviews.append(r)
        save(directory/'deviation_reviews.json', reviews)
        if r['answer']['verdict'] == 'deviated':
            break
    else:
        reviews.append(review_terminal(s, spec, DATA, active, progress, sampler))
    result = dict(spec, effective_nodes=active, planned_nodes=nodes, deviation_reviews=reviews,
                  rollback_target=reviews[-1]['rollback_target'], thread_id=s.thread_id,
                  matched_retained_count=len(kept), max_frame_gap=full.get('max_frame_gap'),
                  stop_reason='first_deviation' if reviews[-1]['rollback_target'] else 'terminal_reviewed')
    save(directory/'result.json', result)
    return result


TERMINAL_PROMPT = '''The original navigation trajectory has ended. Review the instruction and the chronological front-view images below.
Instruction: {instruction}
Images: {frames}
Decide whether the robot took a route that conflicts with the instruction. An unconfirmed landmark or an unfinished instruction alone is not evidence of a wrong route. Return consistent if the images do not establish a conflict.
If deviated, briefly explain the conflict and choose one earlier supplied image where returning could help resume the instruction. Set rollback_frame to that image's frame number. Otherwise set rollback_frame to null.
Return the specified JSON only. Use English for the reason.'''


def run_terminal(case, directory):
    directory.mkdir(parents=True)
    fronts = observations(case['episode'])
    end = len(fronts)-1
    count = min(16, len(fronts))
    frames = sorted({round(i*end/(count-1)) for i in range(count)}) if count > 1 else [0]
    schema = dict(type='object', additionalProperties=False, required=['verdict','reason','rollback_frame'],
                  properties=dict(verdict=dict(type='string', enum=['consistent','deviated']),
                  reason=dict(type='string'), rollback_frame=dict(type=['integer','null'])))
    def validate(r):
        if r.get('verdict') not in ('consistent','deviated') or not r.get('reason'):
            raise ValueError('Invalid terminal verdict')
        if r['verdict'] == 'deviated':
            if type(r.get('rollback_frame')) is not int or r['rollback_frame'] not in frames[:-1]:
                raise ValueError('Rollback must identify an earlier supplied observation')
        elif r.get('rollback_frame') is not None:
            raise ValueError('Consistent answer must not specify a rollback')
        return r
    s = session(directory/'codex', review_config(case))
    prompt = TERMINAL_PROMPT.format(instruction=case['instruction'], frames=', '.join(f'attachment {i+1}=F{f}' for i,f in enumerate(frames)))
    response, answer = s.ask_checked(validate, prompt, [DATA/fronts[f]['native_front']['image'] for f in frames],
                                   schema, label='terminal_only', metadata=dict(frames=frames, current_frame=end))
    selected = answer['rollback_frame']
    target = node(case['number'], 'R', selected, fronts, terminal=True) if selected is not None else None
    if target:
        target['terminal_node'] = False
    review = dict(current_frame=end, terminal_node=True, answer=answer, turn=response['turn'],
                  thread_id=s.thread_id, rollback_target=target['candidate_id'] if target else None)
    result = dict(episode_id=case['episode'], effective_nodes=[target] if target else [],
                  deviation_reviews=[review], rollback_target=review['rollback_target'], thread_id=s.thread_id,
                  sampled_frames=frames, stop_reason='first_deviation' if target else 'terminal_reviewed')
    save(directory/'result.json', result)
    return result
