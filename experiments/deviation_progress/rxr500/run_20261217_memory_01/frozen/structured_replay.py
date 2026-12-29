"""Replay M15 against a frozen local Qwen VLM, without navigation actions."""
import base64
import json
import time
import urllib.request
from pathlib import Path

from .simple_replay import recording
from .structured import SYSTEM, SCHEMA, VERSION, monitor, new_memory


def qwen(port, folder, log):
    url = f'http://127.0.0.1:{port}/v1/chat/completions'
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def ask(frames, data):
        items = [dict(type='text', text=json.dumps(data, ensure_ascii=False))]
        for i in frames:
            image = base64.b64encode((folder / f'{i:04d}.png').read_bytes()).decode()
            items.extend([dict(type='text', text=f'Frame {i}'),
                          dict(type='image_url', image_url=dict(url='data:image/png;base64,' + image))])
        body = dict(model='route53-qwen27b', temperature=0, seed=2, max_tokens=512,
                    structured_outputs=dict(json=SCHEMA), chat_template_kwargs={'enable_thinking':False},
                    messages=[dict(role='system', content=SYSTEM), dict(role='user', content=items)])
        req = urllib.request.Request(url, json.dumps(body).encode(), {'Content-Type':'application/json'})
        start = time.monotonic()
        with client.open(req, timeout=240) as resp:
            raw = json.load(resp)
        choice = raw['choices'][0]
        if choice['finish_reason'] != 'stop':
            raise ValueError(f"Truncated Qwen answer at {data['end']}")
        answer = json.loads(choice['message']['content'])
        print(json.dumps(dict(data=data, frames=frames, answer=answer, usage=raw['usage'],
                              seconds=time.monotonic()-start),ensure_ascii=False), file=log, flush=True)
        return answer
    return ask


def evaluate(sample, expert, port, out, *, until_first=False, read=True):
    instruction, actions, folder = sample
    out.mkdir(parents=True, exist_ok=False)
    memory = new_memory(instruction)
    memory['capture'] = str(folder)
    first = None
    start = time.monotonic()
    with (out/'requests.jsonl').open('w') as log, (out/'decisions.jsonl').open('w') as decisions:
        for step in monitor(memory, actions, qwen(port, folder, log), read=read):
            print(json.dumps(step, ensure_ascii=False), file=decisions, flush=True)
            if step['alarm'] and first is None:
                first = step
                (out/'first_alarm_context.json').write_text(json.dumps(memory,ensure_ascii=False))
                if until_first:
                    break
    result = dict(version=VERSION, expert=expert, read=read, first=first, memory=memory,
                  elapsed=time.monotonic()-start)
    (out/'result.json').write_text(json.dumps(result,ensure_ascii=False))
    return result


def run(opt):
    samples = [(p.stem, recording(p, opt.budget)) for p in opt.inputs]
    if opt.check_inputs:
        print(f'Checked {len(samples)} recording(s) for {VERSION}. No model was run.')
        return
    for name, sample in samples:
        out = opt.out if len(samples) == 1 else opt.out/name
        evaluate(sample, opt.expert, opt.port, out, until_first=opt.until_first)
        print(name, VERSION, out, flush=True)
