"""Three shared Codex turns with agent-selected views of the actual paused prefix."""
from copy import deepcopy
from time import perf_counter

from core.recovery_harness import image_part
from .alarm_review import AlarmReview
from .alarm_review_once import VERDICTS
from .branch_episode import ReviewGate
from .branch_recovery import FIELD_GUIDE, alarm_snapshot
from .codex_branch import CodexAgent, CodexFailure, SPECS, compact, log, text_input
from .memory import save
from .parallel_branch import ParallelBranchEpisode, ParallelMDW


EXPLICIT = deepcopy(SPECS)
observe = next(s for s in EXPLICIT if s['name'] == 'observe')
observe['description'] = 'Show 1-8 explicitly requested frame IDs from 0 through the current frame.'
observe['inputSchema']['properties']['frames']['minItems'] = 1


class Prefix(AlarmReview):
    """Read-only view. Unlike the frozen V1, no call to initial() or select_frames()."""
    def __init__(self, snapshot, image):
        self.image, self.frame = image, snapshot['frame']
        self.memory = snapshot['memory']
        self.progress, self.rows = self.memory['progress'], self.memory['spatiotemporal']
        self.moves = ''.join(r['executed'] for r in self.rows) + self.memory.get('unreviewed', {}).get('executed', '')
        if len(self.moves) != self.frame or not any(
                r['alarm'] and r['end'] == snapshot['alarm_frame'] for r in self.rows):
            raise ValueError('Missing alarm or misaligned prefix')
        self.frames, self.seen = [], set()
        self.state = dict(original_instruction=self.progress['instruction'], memory=self.memory,
                          current_frame=self.frame, alarm_frame=snapshot['alarm_frame'],
                          proposed_stop=snapshot['proposed_stop'], recent_executed=self.moves[-16:])

    def inspect(self, name, args):
        if name != 'observe':
            raise ValueError('Only observe is available during review.')
        ids = args.get('frames') if isinstance(args, dict) else None
        if not isinstance(ids, list) or not 1 <= len(ids) <= 8:
            raise ValueError('Specify 1-8 frame IDs to observe.')
        return self._images(ids)


class PromptGate(ReviewGate):
    def lock(self, plan, reviews):
        t = self.monitor.trace
        self.count += 1
        folder = t.root / f'alarm-{self.count:03d}'
        folder.mkdir()
        snap = alarm_snapshot(self.monitor, plan['actions'][0] == 'stop')
        snap['alarm_frame'] = reviews[-1]['observed_at']
        bank = snap['memory']
        end = bank['spatiotemporal'][-1]['end']
        if end < t.frame:
            bank['unreviewed'] = dict(start=end, end=t.frame, executed=''.join(
                r['executed'][0].upper() for r in t.rows[end+1:]))
        save(folder/'snapshot.json', snap)
        review = Prefix(snap, t.image)
        verdict = self.agent.review(review, t)
        save(folder/'review.json', dict(verdict=verdict, frames=review.frames))
        return dict(verdict=verdict, folder=folder, review=review)


class PromptEpisode(ParallelBranchEpisode):
    def _monitor(self, restored=None):
        self.monitor = ParallelMDW(self.trace, self.world.instruction, self.local)
        self.control = PromptGate(self.monitor, self.strong)


class PromptAgent(CodexAgent):
    def __init__(self, api, prompts):
        super().__init__(api, 'v3')
        self.prompts, self.handbacks = prompts, []

    def review(self, review, trace):
        if self.thread is not None:
            raise CodexFailure('unclosed_alarm')
        self.count += 1
        folder = trace.root / f'alarm-{self.count:03d}'
        start = perf_counter()
        self.thread = self.api.start(True)

        def inspect(name, args, call):
            try:
                if not isinstance(args, dict):
                    raise ValueError('Supply tool arguments as a valid JSON object.')
                images = review.inspect(name, args)
            except ValueError as e:
                log(folder/'observations.jsonl', tool=name, arguments=args, error=str(e), call_id=call)
                return dict(success=False, contentItems=[dict(type='inputText', text=str(e))])
            log(folder/'observations.jsonl', tool=name, arguments=args,
                images=[label for label, _ in images], call_id=call)
            data = []
            for label, path in images:
                data.extend([dict(type='inputText', text=label),
                             dict(type='inputImage', imageUrl=image_part(path)['image_url']['url'])])
            return dict(success=True, contentItems=data)

        if self.handbacks:
            review.state['earlier_handoffs'] = self.handbacks.copy()
        parts = [text_input(self.prompts['review'] + '\n\n' + FIELD_GUIDE), text_input(compact(review.state))]
        def correction(reply):
            if reply not in VERDICTS:
                trace.event('recovery_correction', stage='review', frame=trace.frame, required='verdict')
                return 'Return exactly one verdict: false_alarm, deviation, or uncertain.'

        verdict = self._checked_turn(parts, 'review', folder, inspect, correction)
        if verdict not in VERDICTS:
            raise CodexFailure('invalid_verdict')
        review.frames = [(i, 'requested') for i in sorted(review.seen)]
        trace.event('inference', job='review_agent', frame=trace.frame, verdict=verdict,
                    frames=review.frames, elapsed=perf_counter()-start, thread=self.thread)
        if verdict == 'false_alarm':
            self.close()
        return verdict

    def recover(self, loop, folder):
        if not self.thread:
            raise CodexFailure('missing_review_thread')
        folder.mkdir()
        loop.seen.update(loop.review.seen)
        self._stage(loop, folder, 'select', self.prompts['select'],
                    dict(review_verdict=loop.verdict, current_frame=loop.trace.frame, moves_left=loop.remaining),
                    explicit_views=True)
        if not loop.choice or loop.result is not None:
            raise CodexFailure('missing_choice')
        self._stage(loop, folder, 'execute', self.prompts['execute'],
                    dict(choice=loop.choice, current_frame=loop.trace.frame, moves_left=loop.remaining),
                    explicit_views=True)
        if loop.result is None:
            raise CodexFailure('missing_handoff')
        self.handbacks.append(dict(pause_frame=loop.review.frame, handoff_frame=loop.trace.frame,
                                   mode=loop.choice['mode'], instruction=loop.result['instruction']))
        self.close()
