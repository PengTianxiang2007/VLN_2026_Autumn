"""Apply the local frozen monitor to a new, unlabelled, single-front RGB recording."""
import argparse,json
from pathlib import Path
from urllib.parse import urlparse
from plan import ROOT,HERE,read,sha
from final_replay import task
from inputs import base,sp

def recording(p):
    row=read(p)
    a=row['actions']
    assert a and all(type(i) is int and i in (1,2,3) for i in a[:-1])
    assert type(a[-1]) is int and a[-1] in (0,1,2,3)
    text=row['instruction'].strip()
    if not text:raise ValueError('Missing instruction')
    folder=(p.parent/row['capture']).resolve()
    for t in range(len(a)+int(a[-1]!=0)):
        if not (folder/f'{t:04d}.png').is_file():raise FileNotFoundError(f'Missing view {t} in {folder}')
    return dict(key='sample',instruction=text,capture=str(folder),actions=a)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',type=Path,help='JSON with instruction, actions, capture')
    parser.add_argument('destination',type=Path,help='New directory for request trace and alarms')
    parser.add_argument('--card',choices=['1','2','3','4','6'],default='4')
    parser.add_argument('--port',type=int,help='Loopback vLLM port serving route53-qwen27b')
    args=parser.parse_args()
    cfg=read(HERE/'locked.json')
    for p,h in cfg['sources'].items():assert sha(ROOT/p)==h,p
    url=('http://127.0.0.1:%d/v1/chat/completions'%args.port if args.port else read(sp.PREV/'ports.json')[args.card])
    assert urlparse(url).hostname=='127.0.0.1'
    c=recording(args.input)
    args.destination.mkdir(parents=True,exist_ok=False)
    task(c,args.card,url,base.image,args.destination,cfg)
    trace=read(args.destination/'sample.json')
    result={}
    for s in cfg['settings']:
        w=next((w for w in trace['windows'] if w['decisions'][s['name']]['alarm']),None)
        result[s['name']]=dict(frame=w['end'],proposed_stop=w['stop']) if w else None
    print(json.dumps(result,ensure_ascii=False))
