"""Meter whole native Codex threads without changing any prompt or tool."""
from contextlib import ExitStack
import json
import re
import time

from core.evo_recovery.codex_branch import CodexFailure, server
from core.evo_recovery.prompt_branch import EXPLICIT, PromptAgent


def rate_signal(message):
    """Inspect errors only. Token counts, ordinary user text and slow turns are not 429s."""
    p = message.get('params') or {}
    error = message.get('error') or p.get('error') or (p.get('turn') or {}).get('error')
    if not error and message.get('method')=='error':
        error = p
    if not error:
        return None
    text = json.dumps(error).lower()
    if any(term in text for term in ('insufficient_quota','out of credits','usagelimit',
                                     'usage_limit','usage limit')):
        return 'quota'
    if re.search(r'(?<!\d)429(?!\d)|rate[ _-]?limit|too many requests',text):
        return '429'
    return None


class Metered:
    def __init__(self, api, broker, lane):
        self.api, self.broker, self.lane = api, broker, lane
        self.start, self.release = api.start, api.release
        self.signal = None
        read = api.read

        def watch():
            msg = read()
            signal = rate_signal(msg)
            if signal and signal != self.signal:
                self.signal = signal
                self.broker.throttle(lane, signal)
            return msg
        api.read = watch

    def turn(self, thread, parts, stage, folder, on_tool):
        n = self.broker.stage(self.lane, stage)
        started = time.monotonic()
        calls = 0
        def callback(*args):
            nonlocal calls
            calls += 1
            return on_tool(*args)
        self.signal = None
        try:
            reply = self.api.turn(thread, parts, stage, folder, callback)
        except CodexFailure as e:
            if self.signal:
                raise CodexFailure(self.signal) from e
            raise
        self.broker.turn(self.lane, stage, n, time.monotonic()-started, calls)
        return reply


class PooledAgent(PromptAgent):
    """Keep the same app-server throughout one alarm. Acquire before starting its process."""
    def __init__(self, work, prompts, broker, lane):
        super().__init__(None, prompts)
        self.work, self.broker, self.lane = work, broker, lane
        self.stack = None

    def review(self, review, trace):
        if self.stack is not None:
            raise CodexFailure('unclosed_alarm')
        self.broker.enter(self.lane)
        self.stack = ExitStack()
        self.stack.callback(self.broker.leave, self.lane)
        try:
            raw = self.stack.enter_context(server(self.work, tier='default',
                                                  base=self.prompts['base'], specs=EXPLICIT))
            self.api = Metered(raw, self.broker, self.lane)
            return super().review(review, trace)
        except BaseException:
            self.abort()
            raise

    def abort(self):
        self.thread = None
        if self.stack is not None:
            stack, self.stack = self.stack, None
            stack.close()

    def close(self):
        try:
            super().close()
        finally:
            self.abort()
