"""Replay a single new RGB recording through the frozen landmark finalist."""
import argparse
import time
from pathlib import Path
from PIL import Image
import numpy as np
from bridge import ROOT,cohort,sources
from choose import verify,finalists
from live import LandmarkOnline
from encode import Encoder as TextEncoder
from run_recording import (Reader,Judge,base,stage,transfer,read_front,run,sample_frames,
                           recording,Encoder as ImageEncoder)


def evaluate(c,opt,visual,language):
    folder=opt.out
    folder.mkdir(parents=True,exist_ok=False)
    log=folder/'requests.jsonl'
    root=ROOT/c['capture']
    url=f'http://127.0.0.1:{opt.port}/v1/chat/completions'
    reader=Reader('1',url,c,log)
    reader.http=transfer.LongAnswer(reader.http)
    judge=Judge(url,base.image,log)

    def thumbnail(j):
        if not 0<=j<=reader.end:raise ValueError('noncausal thumbnail')
        with Image.open(root/f'{j:04d}.png') as im:
            return np.asarray(im.convert('RGB').resize((48,36),Image.Resampling.BOX),dtype=np.float32)

    def ask(ids,t,job,prompt,context):
        if not 0<=min(ids)<=max(ids)==t<=reader.end:raise ValueError('noncausal query')
        return judge.ask(c,ids,t,job,prompt,context)

    def classify(t,ids):
        if not 0<=min(ids)<=max(ids)==t==reader.end:raise ValueError('noncausal STOP')
        return stage(c,base.image,url,log,t,ids)

    def review(q):
        n=len(sources.events(log))
        margin=ask(q['ids'],q['t'],q['job'],q['prompt'],q['context'])
        entries=sources.events(log)[n:]
        return dict(**q,margin=margin,attempts=len(entries),seconds=sum(x['seconds'] for x in entries))

    start=time.monotonic()
    agent=LandmarkOnline.with_encoder(c['instruction'],opt.expert,opt.budget,opt.version,
                                     ask,classify,review,language)
    first=None
    for w in run(reader):
        t,s=w['end'],w['start']
        if t!=reader.end:raise ValueError('reader mismatch')
        prefix=c['actions'][:t]
        selected=set(sample_frames(prefix,s,t))
        views={i:read_front(root,i,i in selected) for i in range(len(agent.bank.frames),t+1)}
        keys=[i for i,(_,v) in views.items() if v is not None]
        features=dict(zip(keys,visual([views[i][1] for i in keys]))) if keys else {}
        def image(i,embed):
            return views[i][0],features[i] if embed else None
        d=agent.advance(w,prefix[s:],image,thumbnail)
        base.log(folder/'decisions.jsonl',d)
        print(d,flush=True)
        if d['alarm'] and first is None:
            first=d
            base.write(folder/'first_alarm_context.json',agent.handoff_context())
            if opt.until_first:break
    elapsed=time.monotonic()-start
    base.write(folder/'result.json',dict(version=opt.version,expert=opt.expert,first=first,
               elapsed=elapsed,finished=cohort.now(),inputs=agent.prefix.rows,memory=agent.snapshot()))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('input',type=Path)
    cli.add_argument('out',type=Path)
    cli.add_argument('--expert',required=True,choices=['asena','streamvln'])
    cli.add_argument('--version',default='M19',choices=finalists())
    cli.add_argument('--budget',required=True,type=int)
    cli.add_argument('--port',required=True,type=int)
    cli.add_argument('--until-first',action='store_true')
    opt=cli.parse_args()
    verify()
    if not (0<opt.port<65536 and opt.budget>0):raise ValueError('invalid budget or port')
    evaluate(recording(opt.input),opt,ImageEncoder(),TextEncoder())
