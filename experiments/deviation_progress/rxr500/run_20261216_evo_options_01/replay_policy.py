"""Run an individual frozen option on a new RGB recording, one window at a time."""
import argparse
import json
import time
from functools import lru_cache
from pathlib import Path
from PIL import Image
import numpy as np
from cohorts import HERE, ROOT, read, now
from inputs import base, transfer
from engine import Reader, run
from probe import Judge
from stage import stage
from evaluate_profiles import verify
from replay_one import recording
from choices import requirements
from runtime import Monitor, decide, evidence_at


def local(port):
    if not 1<=port<=65535:
        raise ValueError('Invalid local model port')
    return 'http://127.0.0.1:%d/v1/chat/completions'%port


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',type=Path,help='JSON containing capture, actions and instruction')
    parser.add_argument('destination',type=Path,help='New directory for trace, calls and decisions')
    parser.add_argument('--expert',required=True,choices=('asena','streamvln'))
    parser.add_argument('--version',required=True,help='Use a version listed in frozen.json')
    parser.add_argument('--port',type=int,required=True,help='Loopback endpoint for structured Qwen responses')
    parser.add_argument('--slot',choices=('1','2','3','4','6'),default='4',help='Client slot for the trace log')
    parser.add_argument('--vote-port',type=int,help='Optional dedicated port for binary questions')
    parser.add_argument('--stage-port',type=int,help='Optional dedicated port for four-way questions')
    parser.add_argument('--until-first',action='store_true',help='Stop processing after the first alarm')
    args=parser.parse_args()
    frozen=verify()
    option=frozen['policies'][args.version][args.expert]
    c=recording(args.input)
    out=args.destination
    out.mkdir(parents=True,exist_ok=False)
    log=out/'requests.jsonl'
    reader=Reader(args.slot,local(args.port),c,log)
    reader.http=transfer.LongAnswer(reader.http)
    judge=Judge(local(args.vote_port or args.port),base.image,log)
    @lru_cache(3)
    def thumb(j):
        assert 0<=j<=reader.end
        with Image.open(ROOT/c['capture']/f'{j:04d}.png') as im:
            return np.asarray(im.convert('RGB').resize((48,36),Image.Resampling.BOX),dtype=np.float32)
    def ask(ids,t,name,prompt,ctx):
        assert max(ids)==t<=reader.end
        return judge.ask(c,ids,t,name,prompt,ctx)
    def classify(t,ids):
        assert t==reader.end
        return stage(c,base.image,local(args.stage_port or args.port),log,t,ids)
    monitor=Monitor(c['instruction'],requirements(option),ask,thumb,classify)
    start=time.monotonic()
    windows=[]
    first=None
    for w in run(reader):
        s,t=w['start'],w['end']
        assert reader.end==t
        x=monitor.advance(w,c['actions'][s:t])
        decision=decide(x,{args.version:option})[args.version]
        windows.append(dict(w,decision=decision,signals=evidence_at(x)))
        print(json.dumps(decision),flush=True)
        if decision['alarm'] and first is None:
            first=decision
            if args.until_first:
                break
    result=dict(expert=args.expert,version=args.version,profile=option,first=first,windows=windows,
                evidence=monitor.extra,elapsed=time.monotonic()-start,ended=now())
    base.write(out/'result.json',result)
    print(json.dumps(dict(first_alarm=first,elapsed=result['elapsed'])))


if __name__=='__main__':
    main()
