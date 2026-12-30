"""Online MDW supervision, locked V1 review and a single visual recovery session."""
import json
from time import perf_counter

import requests

from core.recovery_responses import ResponsesTools, post_response
from core.rsi_harness import run_tools
from . import alarm_review_once as v1
from .branch_recovery import BranchRecovery, LiveReview, SYSTEM, TOOLS, VERSION, alarm_snapshot
from .m192_online import LiveMonitor
from .memory import save
from .runtime import Episode


CONNECT_TIMEOUT_S = 600
READ_TIMEOUT_S = 1200
REQUEST_ATTEMPTS = 6


def retry_logger(trace, job):
    def record(**fields):
        trace.event('api_retry', job=job, frame=trace.frame, **fields)
    return record


def fixed10(actions):
    # LiveMonitor checks the proposed STOP first. Only the current boundary can be due.
    if actions and len(actions) % 10 == 0:
        yield len(actions) - 10, len(actions), False


class MDWMonitor(LiveMonitor):
    def __init__(self, trace, instruction, ask):
        super().__init__(trace, instruction, ask, checkpoints=fixed10)

    def _due(self, stop):
        due = super()._due(stop)
        rows = self.memory['spatiotemporal']
        # A handback may fall exactly on a checkpoint already read during external motion.
        return due and (stop or not rows or rows[-1]['end'] != self.trace.frame)


class SequentialTools(ResponsesTools):
    """Require a fresh view between tool decisions, even if a server ignores sequential mode."""
    def __init__(self, endpoint, trace):
        super().__init__(endpoint, timeout=READ_TIMEOUT_S, sequential=True,
                         connect_timeout=CONNECT_TIMEOUT_S, attempts=REQUEST_ATTEMPTS,
                         on_retry=retry_logger(trace, 'recover'))
        self.trace = trace

    def __call__(self, *args, **kwargs):
        start = perf_counter()
        response = super().__call__(*args, **kwargs)
        calls = response['choices'][0]['message']['tool_calls']
        if len(calls) != 1:
            raise RuntimeError('Recovery requires one tool per response')
        self.trace.event('inference', job='recover', frame=self.trace.frame,
                         elapsed=perf_counter()-start, tool=calls[0]['function']['name'],
                         usage=response['usage'])
        return response


class SolAgent:
    """Stateless across interventions. The V1 verdict never carries over as tool history."""
    def __init__(self, key, policy):
        self.key = key
        self.url, self.model, self.effort = (policy[k] for k in ('endpoint', 'model', 'effort'))

    def review(self, review, trace):
        start = perf_counter()
        body = v1.request_body(review.state, review.frames, trace.image, self.model, self.effort)
        with requests.Session() as session:
            session.trust_env = False
            response = post_response(session, self.url, self.key, body,
                                     timeout=(CONNECT_TIMEOUT_S, READ_TIMEOUT_S), attempts=REQUEST_ATTEMPTS,
                                     on_retry=retry_logger(trace, 'review_v1'))
            data = response.json()
        verdict = v1.parse_verdict(data, self.model, self.effort)
        trace.event('inference', job='review_v1', frame=trace.frame, verdict=verdict,
                    frames=review.frames, elapsed=perf_counter()-start, usage=data.get('usage'))
        return verdict

    def recover(self, loop, folder):
        state, images = loop.initial()
        run_tools(folder, json.dumps(state, ensure_ascii=False, separators=(',', ':')),
                  TOOLS, loop.dispatch, lambda: loop.result is not None, key=self.key,
                  model=self.model, effort=self.effort, backend='codebot_responses',
                  transport=SequentialTools(self.url, loop.trace), service_tier=None,
                  first_tool_timeout_s=READ_TIMEOUT_S, next_tool_timeout_s=READ_TIMEOUT_S, finish_on_done=True,
                  https_proxy=None, instructions=SYSTEM, initial_images=images)


class ReviewGate:
    def __init__(self, monitor, agent):
        self.monitor, self.agent = monitor, agent
        self.count = 0

    def lock(self, plan, reviews):
        trace = self.monitor.trace
        self.count += 1
        folder = trace.root / f'alarm-{self.count:03d}'
        folder.mkdir()
        snapshot = alarm_snapshot(self.monitor, plan['actions'][0] == 'stop')
        save(folder/'snapshot.json', snapshot)
        review = LiveReview(snapshot, trace.image)
        verdict = self.agent.review(review, trace)
        if verdict not in v1.VERDICTS:
            raise RuntimeError('No valid V1 verdict')
        save(folder/'review.json', dict(verdict=verdict, frames=review.frames))
        return dict(verdict=verdict, folder=folder, review=review)


class BranchEpisode(Episode):
    """Keep the exact pending native action on release. After a repair start a new session."""
    version = VERSION
    thumbnails = False

    def _monitor(self, restored=None):
        self.monitor = MDWMonitor(self.trace, self.world.instruction, self.local)
        self.control = ReviewGate(self.monitor, self.strong)

    def _execute(self, action):
        # run_tools treats bad tool arguments as recoverable. A simulator/monitor failure
        # after a real action must instead terminate the attempt, never repeat that action.
        try:
            self._commit('external', action, None)
            if self.world.done:
                raise RuntimeError('Environment terminated during a recovery move')
            self.monitor.moved(action)
        except Exception as exc:
            raise RuntimeError('Recovery motion or observation failed') from exc

    def _decide(self, plan, reviews, locked):
        t, start, verdict = self.trace, perf_counter(), locked['verdict']
        trigger = reviews[-1]
        folder = locked['folder']
        record = dict(version=self.version, effective_at=t.frame, observed_at=trigger['observed_at'],
                      decided_at=trigger['decided_at'], proposal=plan['proposal_id'], budget=t.left,
                      prefix=self._prefix(plan), alarm=folder.name, verdict=verdict, option='A',
                      discarded=[], moves=[], strategy=None, handoff_at=None, next_actor='expert')
        result = plan
        if verdict != 'false_alarm':
            self.takeovers += 1
            self.monitor.boundary(t.frame, 'takeover')
            record['takeover_seconds'] = perf_counter() - t.start
            t.event('takeover', frame=t.frame, original_proposal=plan)
            loop = BranchRecovery(locked['review'], t, self._execute, verdict=verdict,
                                  live_memory=self.monitor.memory)
            try:
                self.strong.recover(loop, folder/'recovery')
                if loop.result is None:
                    raise RuntimeError('Recovery exited without handing back')
            except Exception as exc:
                save(folder/'interrupted.json', dict(error=type(exc).__name__, frame=t.frame,
                                                     choice=loop.choice, moves=loop.moves))
                raise
            command = loop.result['instruction']
            save(folder/'handoff.json', dict(choice=loop.choice, moves=loop.moves, **loop.result))
            self.session.close()
            self.session = None
            self.session = self.expert.open(command, [], t)
            self.monitor.boundary(t.frame, 'handoff')
            t.event('adopt', frame=t.frame, option='C', history=[], discarded=plan['actions'],
                    instruction=command, strategy=loop.choice['mode'])
            result = self._predict(self.session, 'native')
            # E is the runtime's movement accounting label, including in-place rotations.
            # The agent's actual choice lives in strategy, independently of step count.
            record.update(option='E' if loop.moves else 'C', strategy=loop.choice['mode'],
                          choice=loop.choice, moves=loop.moves, discarded=plan['actions'],
                          handoff_at=t.frame, handoff_option='C', predicted_chunk=result['actions'],
                          expert_input=dict(instruction=command, history=[]))
        record.update(control_seconds=perf_counter()-start, evidence_end=t.frame)
        self.decisions.append(record)
        t.event('decision', **record)
        return result
