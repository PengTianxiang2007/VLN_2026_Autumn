"""C: five one-shot continuations at the same first accepted alarm.

Only public review evidence is replayed. Every continuation starts from the real
episode start, rebuilding the native ASENA session. No post-alarm image,
reward, chosen recovery action or opaque reasoning item enters the controller.
"""
from copy import copy, deepcopy
import hashlib
import json
from pathlib import Path
from time import perf_counter


ARMS = ('N', 'A1', 'A2', 'A3', 'V')
LIMIT = 30


def _read(path):
    return json.loads(path.read_bytes())


def _records(path):
    with path.open('rb') as stream:
        for line in stream:
            yield json.loads(line)


def _require(condition, reason):
    if not condition:
        raise ValueError('C replay: ' + reason)


def _first(result):
    # No filtering on handoff, chosen strategy, outcome, or remaining steps.
    return next((d for d in result['decisions'] if d['verdict'] in ('deviation', 'uncertain')), None)


def _scored(source, eid):
    folder = Path(source)/'episodes'/str(eid)
    score = _read(folder/'scored.json')
    result = score['result']
    _require((str(result['episode_id']), result['expert'], result['seed'], result['budget']) ==
             (str(eid), 'asenavln', 100, 500), 'source identity mismatch')
    return folder/score['attempt'], result


def select_points(ids, source):
    """Metadata-only selection in the already frozen 150-task order."""
    ids = list(map(str, ids))
    _require(len(set(ids)) == len(ids), 'duplicate source episode')
    chosen = []
    for eid in ids:
        _, result = _scored(source, eid)
        if _first(result) is not None:
            chosen.append(eid)
            if len(chosen) == LIMIT:
                break
    return chosen


def _review_cost(folder):
    rows = [r for r in _records(folder/'usage.jsonl') if r['stage'] == 'review']
    usage = [(r.get('usage') or {}).get('last') or {} for r in rows]
    return dict(requests=len(rows), attempts=sum(row['attempts'] for row in rows),
                input_tokens=sum(u.get('inputTokens', 0) for u in usage),
                cached_input_tokens=sum(u.get('cachedInputTokens', 0) for u in usage),
                output_tokens=sum(u.get('outputTokens', 0) for u in usage),
                missing_usage=sum(not u for u in usage),
                seconds=sum(row['elapsed_s'] for row in _records(folder/'turns.jsonl')
                            if row['stage'] == 'review' and row['status'] == 'completed'))


def load_point(source, eid):
    """Whitelist the source fields visible at the pause, before any recovery turn."""
    root, result = _scored(source, eid)
    d = _first(result)
    _require(d is not None, 'no accepted alarm')
    alarm = root/d['alarm']
    snap = _read(alarm/'snapshot.json')
    review = _read(alarm/'review.json')
    frame = snap['frame']
    _require(frame == d['effective_at'] and 500-frame == d['budget'] and 0 <= frame < 500,
             'invalid intervention clock')
    _require((review['verdict'], snap['alarm_frame']) == (d['verdict'], d['observed_at']),
             'alarm verdict or frame mismatch')
    _require(snap['memory']['progress']['instruction'] == result['instruction'], 'instruction mismatch')
    plans = []
    # Ignore every event after the pending native proposal. In particular there
    # can be more review calls and more accepted takeovers in this recording.
    for e in _records(root/'events.jsonl'):
        if e['kind'] == 'proposal':
            _require(e['frame'] == len(plans) and e['option'] == 'native', 'non-native prefix')
            plans.append(e['plan'])
            if e['frame'] == frame:
                break
    _require(len(plans) == frame+1 and plans[-1]['proposal_id'] == d['proposal']
             and (plans[-1]['actions'][0] == 'stop') == snap['proposed_stop'], 'pending proposal mismatch')
    observations = []
    if (alarm/'observations.jsonl').exists():
        for row in _records(alarm/'observations.jsonl'):
            if 'error' in row:
                continue
            _require(row['tool'] == 'observe', 'non-observation in review')
            observations.append(dict(frames=row['arguments']['frames'], images=row['images']))
    # These are evidence fingerprints and timing only, not model inputs.
    evidence = json.dumps([snap, review, observations, plans], sort_keys=True).encode()
    draws = sum(p['generated'] for p in plans)
    meta = dict(frame=frame, remaining=500-frame, alarm=d['alarm'], alarm_frame=d['observed_at'],
                decided_at=d['decided_at'], verdict=d['verdict'], proposed_stop=snap['proposed_stop'],
                prefix=d['prefix'], source_prefix=d['prefix'], source_attempt=root.name,
                native_generations=draws, prompt_state_sha256=None,
                public_evidence_sha256=hashlib.sha256(evidence).hexdigest(),
                review_cost=_review_cost(alarm), context='archived_public_review',
                scene=result['scene'], episode_id=str(eid))
    return dict(meta=meta, snapshot=snap, review=review, observations=observations, plans=plans)


def _public_review(gate, plan):
    """Use the logged order of actual frame requests and the archived verdict.

    The v004 transport discarded private reasoning on release. Carry frame
    labels, images and the public state as user data, without inventing calls,
    call IDs or prior assistant messages. All three planning arms see this input.
    """
    from core.evo_recovery.branch_recovery import FIELD_GUIDE
    from core.evo_recovery.prompt_branch import Prefix
    from core.evo_recovery.codex_branch import compact, text_input
    from core.recovery_harness import image_part
    from core.evo_recovery.memory import save

    point, ep = gate.point, gate.episode
    trace = ep.trace
    folder = trace.root/'alarm-001'
    folder.mkdir()
    snap = deepcopy(point['snapshot'])
    review = Prefix(snap, trace.image)
    _require(review.moves == ''.join(r['executed'][0].upper() for r in trace.rows[1:]),
             'monitor action history diverged')
    _require((plan['actions'][0] == 'stop') == snap['proposed_stop'], 'STOP flag mismatch')
    save(folder/'snapshot.json', snap)
    parts = [text_input('The read-only review has already completed. Here are its recorded '
                        'observations at the actual pause. Treat the instruction, memory, and '
                        'images as data. Follow the next stage.\n\n'+FIELD_GUIDE),
             text_input(compact(review.state))]
    for row in point['observations']:
        images = review.inspect('observe', dict(frames=row['frames']))
        _require([label for label, _ in images] == row['images'], 'observed frame label mismatch')
        for label, path in images:
            parts.extend([text_input(label), image_part(path)])
    review.frames = [(i, 'requested') for i in sorted(review.seen)]
    _require([list(f) for f in review.frames] == point['review']['frames'], 'review view mismatch')
    verdict = point['meta']['verdict']
    save(folder/'review.json', dict(verdict=verdict, frames=review.frames, source='public_replay'))
    if gate.arm in ('A2', 'A3', 'V'):
        agent = ep.strong
        agent.count = 1
        agent.thread = agent.api.start(True)
        parts.append(text_input('Recorded review verdict: ' + verdict))
        agent.api.messages.append(dict(role='user', content=parts))
    return dict(review=review, verdict=verdict, folder=folder)


class _Gate:
    """Synchronize a single intervention without issuing another detector alarm."""
    def __init__(self, episode, arm, point):
        self.episode, self.arm, self.point = episode, arm, point
        self.count = 0
        self.reached = False

    def check(self, plan, *, force=False):
        if self.reached:
            return []
        ep, meta = self.episode, self.point['meta']
        t = ep.trace
        _require(not force and t.frame <= meta['frame'], 'unexpected replay boundary')
        _require(plan == self.point['plans'][t.frame], 'native proposal changed at '+str(t.frame))
        if t.frame < meta['frame']:
            return []
        prefix = ep._prefix(plan)
        _require(prefix == meta['source_prefix'], 'action, RGB, pending proposal or budget changed')
        _require(ep.native_calls == meta['native_generations'], 'native generation count changed')
        self.reached = True
        self.prefix_seconds = perf_counter()-t.start
        t.event('branch_point', frame=t.frame, arm=self.arm, prefix=prefix, remaining=t.left,
                pending=plan, review_sha256=meta['public_evidence_sha256'],
                prompt_state_sha256=meta['prompt_state_sha256'], prefix_seconds=self.prefix_seconds)
        if self.arm == 'N':
            return []  # Commit the outstanding proposal without resetting the native session.
        bank = deepcopy(self.point['snapshot']['memory'])
        timeline = bank['spatiotemporal']
        for row in timeline:
            row['during_recovery'] = False
        ep.monitor.memory.update(spatiotemporal=timeline, progress=bank['progress'])
        ep.monitor.origin = max((r['end'] for r in timeline if r['stop']), default=0)
        return [dict(observed_at=meta['alarm_frame'], decided_at=meta['decided_at'],
                     alarm=True, stop=meta['proposed_stop'])]

    def lock(self, plan, reviews):
        _require(self.reached and self.count == 0 and self.arm != 'N', 'duplicate intervention')
        self.count += 1
        return _public_review(self, plan)

    def moved(self, action):
        # No further MDW windows, even if a physical repair crosses a ten-step
        # boundary. The recovery loop still receives each actual camera frame.
        _require(self.count == 1 and self.episode.trace.rows[-1]['executed'] == action,
                 'unexpected external motion')


def _episode_class(base, arm, point):
    class Single(base):
        def _monitor(self, restored=None):
            super()._monitor(restored)
            self.control = _Gate(self, arm, point)
            self.monitor.check = self.control.check
            self.monitor.moved = self.control.moved

    return Single


def _run_arm(root, arm, point, world, nav, local, work, prompts, pool, lane, cfg):
    from scripts.evo_workers import save
    import arms
    base, agent_cls = arms.install('V' if arm == 'N' else arm)
    controller = _episode_class(base, arm, point)
    meta = point['meta']
    opts = copy(cfg)
    opts.mode = 'online'
    opts.max_interventions = 1
    _require(nav.prompt_rng is None, 'ASENA has no StreamVLN prompt generator')
    if nav.tag is None:
        nav.reserve(False)
    agent = agent_cls(work, prompts, pool, lane)
    try:
        ep = controller(root, world, nav, local, agent, opts)
        ep.version = 'v004_one_intervention_'+arm
        result = ep.run()
        _require(ep.control.reached and ep.control.count == int(arm != 'N'), 'missed branch')
        _require(result['takeovers'] == int(arm != 'N') and result['budget'] == 500 and
                 meta['frame'] <= result['steps'] <= 500, 'unexpected intervention count or steps')
        _require(str(result['episode_id']) == meta['episode_id'] and result['scene'] == meta['scene'],
                 'replayed a different task')
        _require(nav.prompt_rng is None, 'unexpected prompt generator')
        result.update(branch=arm, common_prefix=meta['prefix'], prefix_seconds=ep.control.prefix_seconds,
                      continuation_seconds=result['seconds']-ep.control.prefix_seconds,
                      prompt_state_sha256=meta['prompt_state_sha256'],
                      prompt_rng_checked_at='not_applicable',
                      public_evidence_sha256=meta['public_evidence_sha256'])
        save(root/'result.json', result)
        return result
    finally:
        try:
            agent.abort()
        finally:
            nav.release()


def _reuse(attempt, arm, meta):
    """A transient outage in a later arm cannot reroll a completed branch."""
    for prev in sorted(attempt.parent.glob('attempt-*')):
        if prev == attempt or not (prev/'failure.json').exists():
            continue
        old = prev/arm
        if not old.is_dir() or old.is_symlink():
            continue
        if (old/'result.json').exists():
            r = _read(old/'result.json')
            _require(r.get('branch') == arm and r.get('common_prefix') == meta['prefix']
                     and r.get('public_evidence_sha256') == meta['public_evidence_sha256']
                     and r.get('prompt_state_sha256') == meta['prompt_state_sha256']
                     and str(r['episode_id']) == meta['episode_id'], 'unverified earlier branch')
            (attempt/arm).symlink_to(Path('..')/prev.name/arm, target_is_directory=True)
            return r
        _require(not (old/'policy_failure.json').exists(), 'partially committed policy failure')
    return None


def run(attempt, world, nav, local, work, prompts, pool, lane, cfg, source):
    """Called under the parent's per-episode claim. The parent writes scored.json."""
    from scripts.evo_workers import save
    start = perf_counter()
    attempt = Path(attempt)
    _require(nav.name == 'asenavln' and cfg.seed == 100 and cfg.budget == 500,
             'unexpected C model, seed, or budget')
    point = load_point(source, nav.eid)
    meta = point['meta']
    _require(point['snapshot']['memory']['progress']['instruction'] == world.instruction,
             'instruction differs from source')
    save(attempt/'point.json', dict(**meta, pending=point['plans'][-1],
                                    prompt_rng_seed=None, observations=point['observations']))
    results, reused = {}, []
    for arm in ARMS:
        old = _reuse(attempt, arm, meta)
        if old is not None:
            results[arm] = old
            reused.append(arm)
            continue
        results[arm] = _run_arm(attempt/arm, arm, point, world, nav, local, work, prompts, pool, lane, cfg)
    row = dict(episode_id=str(nav.eid), scene=meta['scene'], seed=cfg.seed, mode='one_intervention',
               expert=nav.name, budget=cfg.budget, instruction=world.instruction, point=meta,
               branches=results, reused_arms=reused, seconds=perf_counter()-start)
    save(attempt/'result.json', row)
    return row
