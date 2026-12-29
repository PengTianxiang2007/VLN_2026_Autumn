"""Offline RGB recording and localhost Qwen transport for the simple supervisor."""
import base64
import json
import time
import urllib.request
from pathlib import Path

from .simple import VERSION, checkpoints, monitor


def recording(path, budget):
    data = json.loads(path.read_text())
    actions, instruction = data['actions'], data['instruction'].strip()
    if (not instruction or not isinstance(actions, list) or not actions
            or any(type(a) is not int or a not in (0, 1, 2, 3) for a in actions)
            or 0 in actions[:-1]):
        raise ValueError(f'Invalid instruction or actions in {path}')
    steps = len(actions) - int(actions[-1] == 0)
    if steps > budget or not next(checkpoints(actions), None):
        raise ValueError(f'Over budget or no complete checkpoint in {path}')
    folder = (path.parent / data['capture']).resolve()
    for t in range(steps + 1):
        frame = folder / f'{t:04d}.png'
        if not frame.is_file():
            raise FileNotFoundError(frame)
    return instruction, actions, folder


def qwen(port, folder, log):
    url = f'http://127.0.0.1:{port}/v1/chat/completions'
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def ask(instruction, frames, prompt, context):
        items = [dict(type='text', text='Instruction: ' + instruction + '\n' + context)]
        for i in frames:
            png = (folder / f'{i:04d}.png').read_bytes()
            image = 'data:image/png;base64,' + base64.b64encode(png).decode()
            items.extend([dict(type='text', text=f'Frame {i}'),
                          dict(type='image_url', image_url=dict(url=image))])
        body = dict(model='route53-qwen27b', temperature=0, seed=2, max_tokens=1,
                    allowed_token_ids=[9175, 2665], logprobs=True, top_logprobs=20,
                    chat_template_kwargs={'enable_thinking': False},
                    messages=[dict(role='system', content=prompt), dict(role='user', content=items)])
        req = urllib.request.Request(url, json.dumps(body).encode(), {'Content-Type':'application/json'})
        start = time.monotonic()
        with client.open(req, timeout=180) as response:
            choice = json.load(response)['choices'][0]
        answer = choice['message']['content']
        top = choice['logprobs']['content'][0]['top_logprobs']
        lp = {x['token']: x['logprob'] for x in top}
        if answer not in ('Yes', 'No') or answer not in lp:
            raise ValueError('Missing Yes/No response or score')
        floor = min(lp.values())
        margin = round(lp.get('No', floor) - lp.get('Yes', floor), 5)
        print(json.dumps(dict(end=frames[-1], ids=frames, context=context, answer=answer,
                              margin=margin, seconds=time.monotonic()-start)), file=log, flush=True)
        return margin
    return ask


def evaluate(sample, opt, out):
    instruction, actions, folder = sample
    out.mkdir(parents=True, exist_ok=False)
    memory = dict(instruction=instruction, capture=str(folder), timeline=[])
    first = None
    start = time.monotonic()
    with (out/'requests.jsonl').open('w') as log, (out/'decisions.jsonl').open('w') as decisions:
        for step in monitor(memory, actions, qwen(opt.port, folder, log)):
            print(json.dumps(step), file=decisions, flush=True)
            if step['alarm'] and first is None:
                first = step
                (out/'first_alarm_context.json').write_text(json.dumps(memory, ensure_ascii=False))
                if opt.until_first:
                    break
    result = dict(version=VERSION, expert=opt.expert, first=first, memory=memory,
                  elapsed=time.monotonic()-start)
    (out/'result.json').write_text(json.dumps(result, ensure_ascii=False))


def run(opt):
    samples = [(p.stem, recording(p, opt.budget)) for p in opt.inputs]
    if opt.check_inputs:
        print(f'Checked {len(samples)} recording(s) for {VERSION}. No model was run.')
        return
    for name, sample in samples:
        out = opt.out if len(samples) == 1 else opt.out / name
        evaluate(sample, opt, out)
        print(name, VERSION, out, flush=True)
