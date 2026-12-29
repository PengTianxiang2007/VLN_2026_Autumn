"""Replay structured supervision against a frozen local Qwen VLM."""
import base64
import json
import time
import urllib.request
from pathlib import Path

from . import route_review, route_review_interval, route_review_stop
from .simple_replay import recording
from .structured import SYSTEM, SCHEMA, VERSION, monitor, new_memory


def prediction(port, folder, system, *, schema=None, labels=None, fixed_spacing=False):
    """Return one original reply. A checkpoint can log several replies together."""
    if (schema is None) == (labels is None):
        raise ValueError("Specify a JSON schema or allowed single-token labels")
    output = dict(json=schema)
    if fixed_spacing:
        # The default JSON grammar permits unbounded blank lines between fields.
        from xgrammar import Grammar
        spec = Grammar.from_json_schema(json.dumps(schema), any_whitespace=False, separators=(', ', ': '))
        output = dict(grammar=str(spec))
    url = f'http://127.0.0.1:{port}/v1/chat/completions'
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def ask(frames, data):
        text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
        items = [dict(type='text', text=text)]
        for i in frames:
            image = base64.b64encode((folder / f'{i:04d}.png').read_bytes()).decode()
            items.extend([dict(type='text', text=f'Frame {i}'),
                          dict(type='image_url', image_url=dict(url='data:image/png;base64,' + image))])
        body = dict(model='route53-qwen27b', temperature=0, seed=2,
                    chat_template_kwargs={'enable_thinking':False},
                    messages=[dict(role='system', content=system), dict(role='user', content=items)])
        if schema is not None:
            body.update(max_tokens=512, structured_outputs=output)
        else:
            body.update(max_tokens=1, allowed_token_ids=list(labels), logprobs=True, top_logprobs=20)
        req = urllib.request.Request(url, json.dumps(body).encode(), {'Content-Type':'application/json'})
        start = time.monotonic()
        with client.open(req, timeout=240) as resp:
            raw = json.load(resp)
        choice = raw['choices'][0]
        answer = choice['message']['content']
        if schema is not None:
            if choice['finish_reason'] != 'stop':
                failure = ValueError(f"Truncated Qwen answer at frame {frames[-1]} ({choice['finish_reason']})")
                failure.partial_response = answer
                raise failure
            answer = json.loads(answer)
        elif answer not in labels.values():
            raise ValueError(f"Unexpected answer at frame {frames[-1]}: {answer!r}")
        return dict(data=data, frames=frames, answer=answer, usage=raw['usage'],
                    seconds=time.monotonic()-start)
    return ask


def qwen(port, folder, log, *, system=SYSTEM, schema=SCHEMA, fixed_spacing=False):
    query = prediction(port, folder, system, schema=schema, fixed_spacing=fixed_spacing)
    def ask(frames, data):
        reply = query(frames, data)
        print(json.dumps(reply, ensure_ascii=False), file=log, flush=True)
        return reply['answer']
    return ask


def reader(version, port, folder, log):
    if version in route_review_interval.VERSIONS:
        return route_review_interval.reader(port, folder, log)
    initial = qwen(port, folder, log)
    if version not in (route_review.VERSION, route_review_stop.VERSION):
        return initial
    followup = qwen(port, folder, log, system=route_review.FOLLOWUP_SYSTEM,
                    schema=route_review.FOLLOWUP_SCHEMA)

    def ask(ids, data):
        return (initial if 'words' in data else followup)(ids, data)
    return ask


def evaluate(sample, expert, port, out, *, until_first=False, read=True, version=VERSION):
    instruction, actions, folder = sample
    if not read and version in route_review_interval.VERSIONS:
        raise ValueError("Interval review uses the recorded route memory. Use the experimental masks for ablations.")
    out.mkdir(parents=True, exist_ok=False)
    memory = new_memory(instruction)
    memory['capture'] = str(folder)
    first = None
    start = time.monotonic()
    with (out/'requests.jsonl').open('w') as log, (out/'decisions.jsonl').open('w') as decisions:
        ask = reader(version, port, folder, log)
        if version in route_review_interval.VERSIONS:
            if version in route_review_interval.BINARY_END:
                from functools import partial
                from . import arrival
                stop = arrival.make_judge(route_review.VERSION, port, folder, log)
                judge = partial(arrival.terminal, ask=stop, version=route_review.VERSION)
            else:
                judge = route_review_interval.judge(port, folder, log, version)
            stream = route_review_interval.monitor(memory, actions, ask, judge,
                                                  prepare=route_review_interval.input_for(version))
        elif version == VERSION:
            stream = monitor(memory, actions, ask, read=read)
        else:
            from . import arrival
            judge = arrival.make_judge(version, port, folder, log)
            stream = arrival.monitor(memory, actions, ask, judge, version)
        for step in stream:
            print(json.dumps(step, ensure_ascii=False), file=decisions, flush=True)
            if step['alarm'] and first is None:
                first = step
                (out/'first_alarm_context.json').write_text(json.dumps(memory,ensure_ascii=False))
                if until_first:
                    break
    result = dict(version=version, expert=expert, read=read, first=first, memory=memory,
                  elapsed=time.monotonic()-start)
    (out/'result.json').write_text(json.dumps(result,ensure_ascii=False))
    return result


def run(opt):
    samples = [(p.stem, recording(p, opt.budget)) for p in opt.inputs]
    if opt.check_inputs:
        print(f'Checked {len(samples)} recording(s) for {opt.version}. No model was run.')
        return
    for name, sample in samples:
        out = opt.out if len(samples) == 1 else opt.out/name
        evaluate(sample, opt.expert, opt.port, out, until_first=opt.until_first, version=opt.version)
        print(name, opt.version, out, flush=True)
