"""Adapt the project's Responses tool transport to the three-turn V3-B controller."""
from collections import Counter
import json
from time import perf_counter
from uuid import uuid4

import requests

from core.evo_recovery.branch_episode import CONNECT_TIMEOUT_S, READ_TIMEOUT_S, REQUEST_ATTEMPTS
from core.evo_recovery.codex_branch import MODEL, EFFORT, CodexFailure, log
from core.evo_recovery.prompt_branch import EXPLICIT, PromptAgent
from core.recovery_responses import ResponsesTools

ENDPOINT = 'https://codebot.one/v1/responses'
MAX_CONSECUTIVE_REJECTIONS = 3


def api_base_prompt(base):
    """Adapt archived Codex prompts to the API's native image delivery."""
    before, marker, rest = base.partition('\nFor JavaScript tool calls, display results in the same call.')
    if not marker:
        return base
    _, end, after = rest.partition('Do not print base64 or repeat a movement to see its result.')
    if not end:
        return base
    return before + '\nDo not repeat a movement to see its result.' + after


class Direct(requests.Session):
    """One HTTP session per alarm. Record attempts without bodies, credentials or headers."""
    def __init__(self, owner):
        super().__init__()
        self.trust_env = False
        self.owner = owner

    @property
    def request_attempts(self):
        """HTTP sends in this exchange, including immediate route changes."""
        return self.owner.attempt

    def post(self, url, **kwargs):
        owner = self.owner
        started = perf_counter()
        owner.attempt += 1
        row = dict(stage=owner.stage, exchange=owner.exchange, attempt=owner.attempt)
        try:
            response = super().post(url, **kwargs)
            row.update(http=response.status_code,
                       bytes=int(response.request.headers.get('Content-Length',0)))
            return response
        except requests.RequestException as exc:
            row['error'] = type(exc).__name__
            raise
        finally:
            row['seconds'] = round(perf_counter()-started,4)
            log(owner.folder/'http.jsonl', **row)
            if row.get('http') in (402,429):
                owner.pool.throttle(owner.lane,'429' if row['http']==429 else 'quota')


def usage_fields(u):
    cache = u.get('input_tokens_details') or {}
    output = u.get('output_tokens_details') or {}
    return dict(inputTokens=u['input_tokens'], cachedInputTokens=cache.get('cached_tokens',0),
                cacheWriteInputTokens=cache.get('cache_write_tokens',0),
                outputTokens=u['output_tokens'], reasoningOutputTokens=output.get('reasoning_tokens',0),
                totalTokens=u.get('total_tokens',u['input_tokens']+u['output_tokens']))


def tool_content(items):
    parts = []
    for p in items:
        if p['type']=='inputText':
            parts.append(dict(type='text',text=p['text']))
        elif p['type']=='inputImage':
            parts.append(dict(type='image_url',image_url=dict(url=p['imageUrl'])))
        else:
            raise CodexFailure('invalid_tool_content')
    return parts


class ResponsesThread:
    """Keep one ordered history through review, select and execute; reset at the next alarm."""
    def __init__(self, base, pool, lane):
        self.base, self.pool, self.lane = api_base_prompt(base), pool, lane
        self.thread = None
        self.tools = [dict(type='function',function=dict(name=s['name'],description=s['description'],
                      parameters=s['inputSchema'],strict=False)) for s in EXPLICIT]

    def start(self, tools):
        if not tools or self.thread is not None:
            raise CodexFailure('unexpected_thread')
        self.pool.enter(self.lane)
        try:
            self.key = self.pool.credential(self.lane)
            self.session = Direct(self)
            self.transport = ResponsesTools(ENDPOINT, rsi=True, service_tier='default',
                timeout=READ_TIMEOUT_S, connect_timeout=CONNECT_TIMEOUT_S,
                attempts=REQUEST_ATTEMPTS, on_retry=self.retry)
            self.messages = [dict(role='system',content=self.base)]
            self.usage = Counter()
            self.exchange = 0
            self.thread = str(uuid4())
            return self.thread
        except BaseException:
            self.pool.leave(self.lane)
            raise

    def retry(self, **fields):
        log(self.folder/'api_retries.jsonl', stage=self.stage, exchange=self.exchange, **fields)

    def release(self, thread):
        if thread!=self.thread or not thread:
            raise CodexFailure('wrong_thread')
        try:
            self.session.close()
        finally:
            self.thread = self.messages = self.transport = self.key = self.session = None
            self.pool.leave(self.lane)

    def request(self):
        self.exchange += 1
        self.attempt = 0
        try:
            reply = self.transport(self.session,self.key,MODEL,self.messages,EFFORT,self.tools)
        except RuntimeError as exc:
            reason = {'Responses HTTP 401':'login','Responses HTTP 403':'login',
                      'Responses HTTP 402':'quota','Responses HTTP 404':'model',
                      'Responses HTTP 429':'429'}.get(str(exc))
            if reason:
                raise CodexFailure(reason) from None
            raise
        u = reply.get('usage')
        if u and 'input_tokens' in u and 'output_tokens' in u:
            last = usage_fields(u)
            self.usage.update(last)
            usage = dict(total=dict(self.usage),last=last)
        else:
            usage = None
        log(self.folder/'usage.jsonl',stage=self.stage,exchange=self.exchange,
            attempts=self.attempt,usage=usage)
        return reply['choices'][0]['message']['tool_calls']

    def turn(self, thread, parts, stage, folder, on_tool, *, correction=None):
        if not thread or thread!=self.thread or any(p['type']!='text' for p in parts):
            raise CodexFailure('invalid_turn')
        start = perf_counter()
        n = self.pool.stage(self.lane,stage)
        self.folder,self.stage = folder,stage
        info = dict(thread=thread,turn=str(uuid4()),stage=stage,model=MODEL,effort=EFFORT,
                    service_tier='default',backend='responses')
        log(folder/'turns.jsonl',status='started',**info)
        self.messages.append(dict(role='user',content=parts))
        replies = {}
        rejected = 0
        try:
            while True:
                calls = self.request()
                text = ''
                for item in self.transport.last_output:
                    if item['type']=='message':
                        text = ''.join(p['text'] for p in item['content'] if p['type']=='output_text').strip()
                if not calls:
                    # Stay in the same history, permit and call-ID cache. A network
                    # exception never reaches this completed-response branch.
                    reminder = correction(text) if correction else None
                    if reminder:
                        correction = None
                        self.messages.append(dict(role='user', content=reminder))
                        continue
                    break
                if len(calls)!=1:
                    raise CodexFailure('nonsequential_tools')
                call = calls[0]
                cid, fn = call['id'],call['function']
                if not cid:
                    raise CodexFailure('missing_call_id')
                if cid in replies:
                    old, content, success = replies[cid]
                    if old!=fn:
                        raise CodexFailure('conflicting_call_id')
                else:
                    try:
                        args = json.loads(fn['arguments'])
                    except (json.JSONDecodeError, TypeError):
                        args = None
                    result = on_tool(fn['name'],args,cid)
                    success = result['success']
                    rejected = 0 if success else rejected + 1
                    content = tool_content(result['contentItems'])
                    replies[cid] = (fn,content,success)
                self.messages.append(dict(role='tool',tool_call_id=cid,content=content))
                # The controller has already validated and stored the handoff.
                # Finish locally so a closing HTTP exchange cannot undo it.
                if stage == 'execute' and fn['name'] == 'handoff' and success:
                    break
                if rejected >= MAX_CONSECUTIVE_REJECTIONS:
                    # Leave the final acceptance check to the controller. Never
                    # execute an unbounded sequence of rejected tool calls.
                    break
        except BaseException:
            log(folder/'turns.jsonl',status='failed',calls=len(replies),
                elapsed_s=round(perf_counter()-start,3),**info)
            raise
        elapsed = perf_counter()-start
        log(folder/'turns.jsonl',status='completed',calls=len(replies),elapsed_s=round(elapsed,3),**info)
        self.pool.turn(self.lane,stage,n,elapsed,len(replies))
        return text


class ApiAgent(PromptAgent):
    """Only the thread backend changes. PromptAgent still owns every navigation decision."""
    def __init__(self, work, prompts, broker, lane):
        super().__init__(ResponsesThread(prompts['base'],broker,lane),prompts)

    def _checked_turn(self, parts, stage, folder, dispatch, correction):
        return self.api.turn(self.thread, parts, stage, folder, dispatch, correction=correction)

    def abort(self):
        self.close()
