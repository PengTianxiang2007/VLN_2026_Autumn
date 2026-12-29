"""Measure independent observations at the first development alarm, using only the causal inputs."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import sys
import tarfile
from time import perf_counter
import urllib.request
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
PREV=OUT.parent/'run_20261226_05_transfer/first'
sys.path.insert(0,str(ROOT))
from scripts.evo_workers import save,digest,utc

TASK="""You see a person's indoor route so far. Infer where the person is along the instruction,
independently of any other navigator. Each frame is a real forward view, in chronological order.
The last image shows NOW. F tries 25 cm, L/R turn 15 degrees. Repeated F can hit a wall.
Use the ORDER of rooms and the actual turns and crossings. A landmark in view may still be ahead,
behind after passing, or the wrong instance. A turn to look back does not prove leaving a room.
Choose one displayed frame for evidence and describe ONE visual fact in under 16 words.
Choose status ARRIVED if the required sequence has plausibly reached the specified stopping spot
(within a few steps, even facing away), GO if a specific traversal or approach is still required,
UNSURE if you cannot localize. Do not confuse seeing the final destination with reaching it.
For GO, give the first needed direction from the CURRENT camera. Slight means 45 degrees,
left/right mean 90 degrees, back means turn around. Write a short remaining route in natural
English for a new walker starting at this exact view. State the first action directly. Include
the original final goal, its side, and any uncompleted requirements. No long backstory, conditional
plans, numbered steps, guesses about unseen rooms, or references to frame numbers. Use at most
60 words. For ARRIVED or UNSURE use NONE and an empty instruction. Return one JSON object."""
DIRECTIONS=['AHEAD','SLIGHT_LEFT','SLIGHT_RIGHT','LEFT','RIGHT','BACK','NONE']
FIELDS=dict(evidence={'type':'integer'},fact={'type':'string'},status={'enum':['ARRIVED','GO','UNSURE']},
            direction={'enum':DIRECTIONS},route={'type':'string'})
SCHEMA={'type':'object','properties':FIELDS,'additionalProperties':False,'required':list(FIELDS)}
MODES=['fast','deliberate']


def raw(p):return json.loads(p.read_bytes())


def records():
    tasks=sorted(PREV.glob('episode-*/scored.json'),key=lambda p:int(p.parent.name.split('-')[-1]))
    assert len(tasks)==48
    result=[]
    for p in tasks:
        s=raw(p)
        if not s['alerts']:continue
        with tarfile.open(p.parent/s['archive'],'r:') as tf:
            stream=(json.loads(x) for x in tf.extractfile('events.jsonl'))
            v=next(x for x in stream if x.get('job')=='assess')
            assert max(v['frames'])==v['frame'] and v['frame']<=s['steps']
            data={k:v['data'][k] for k in ('instruction','current','between_views')}
            assert data['current']==v['frame'] and data['instruction']==s['instruction']
            pics={i:tf.extractfile(f'rgb/{i:04d}.png').read() for i in v['frames']}
            assert 1<=len(pics)==len(v['frames'])<=8
            result.append((s['eid'],data,pics))
    assert len(result)==20
    return result


def body(mode,data,pics):
    items=[dict(type='text',text=json.dumps(data,ensure_ascii=False))]
    for i,v in pics.items():
        b=base64.b64encode(v).decode()
        items.extend([dict(type='text',text=f'Frame {i}'),
                      dict(type='image_url',image_url=dict(url='data:image/png;base64,'+b))])
    return json.dumps(dict(model='route53-qwen27b',temperature=0,seed=2,
        chat_template_kwargs=dict(enable_thinking=mode=='deliberate'),
        messages=[dict(role='system',content=TASK),dict(role='user',content=items)],
        structured_outputs=dict(json=SCHEMA),max_tokens=2048 if mode=='deliberate' else 512),
        ensure_ascii=False).encode()


def question(port,payload,pics):
    client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    query=urllib.request.Request(f'http://127.0.0.1:{port}/v1/chat/completions',
                                payload,{'Content-Type':'application/json'})
    start=perf_counter()
    with client.open(query,timeout=300) as f:rec=json.load(f)
    choice=rec['choices'][0]
    try:
        a=json.loads(choice['message']['content'])
        valid=choice['finish_reason']=='stop' and isinstance(a,dict) and set(a)==set(FIELDS)
        valid=valid and a['direction'] in DIRECTIONS and a['status'] in FIELDS['status']['enum']
        valid=valid and a['evidence'] in pics and type(a['evidence'])==int and isinstance(a['route'],str)
        valid=valid and (a['status']=='GO')==(a['direction']!='NONE')==bool(a['route'].strip())
    except (KeyError,ValueError,TypeError):
        a=None;valid=False
    return dict(valid=valid,answer=a if valid else None,finish=choice['finish_reason'],
                usage=rec['usage'],seconds=round(perf_counter()-start,3))


def main():
    p=argparse.ArgumentParser()
    p.add_argument('service',type=Path)
    p.add_argument('--count',type=int,default=20)
    args=p.parse_args()
    state=raw(args.service/'status.json')
    assert state['phase']=='ready'
    jobs=records()
    assert args.count in (2,20)
    if not (OUT/'launch.json').is_file():
        save(OUT/'launch.json',dict(utc=utc(),code=digest(HERE/'read.py'),service=state,
             ids=[e for e,_,_ in jobs],modes=MODES,supervisor_seed=2))
        (OUT/'snapshot.py').write_bytes((HERE/'read.py').read_bytes())
    launch=raw(OUT/'launch.json')
    assert digest(HERE/'read.py')==launch['code'] and launch['ids']==[e for e,_,_ in jobs]
    for eid,data,pics in jobs[:args.count]:
        for mode in MODES:
            out=OUT/f'{eid}_{mode}.json'
            payload=body(mode,data,pics)
            tag=hashlib.sha256(payload).hexdigest()
            if out.exists():
                assert raw(out)['sha256']==tag
                continue
            print(utc(),'start',eid,mode,flush=True)
            rec=question(state['port'],payload,pics)
            save(out,dict(utc=utc(),eid=eid,mode=mode,sha256=tag,frames=list(pics),**rec))
            print(utc(),eid,mode,rec['valid'],rec['finish'],rec['seconds'],rec['usage']['completion_tokens'],flush=True)


if __name__=='__main__':main()
