"""Per-window recording supervisor for lower-risk M-series candidates."""
import argparse
import time
from pathlib import Path

import numpy as np
from PIL import Image
from run_recording import (Reader, Judge, stage, base, cohort, ROOT, transfer, run,
                           sample_frames, read_front, Encoder, recording)
from policy_runtime import Prefix, local_delta
from supported import PANEL, apply


class SupportedOnline:
    def __init__(self,instruction,expert,budget,version,ask,classify):
        self.prefix=Prefix(instruction,expert,budget,ask,classify)
        self.bank=self.prefix.bank
        self.rule=PANEL[version]

    def advance(self,window,executed,image,thumbnail):
        start=time.monotonic()
        t=window['end']
        delta=local_delta(self.prefix.actions+list(executed),window['start'],t,thumbnail)
        r=self.prefix.advance(window,executed,image,delta)
        decision=apply(r,self.prefix.expert,self.rule)
        self.bank.record_decision(r,decision,r['info']['frames'],elapsed=time.monotonic()-start)
        return dict(frame=t,stop=r['stop'],**decision)


def evaluate(c,args,encoder):
    out=args.out
    out.mkdir(parents=True,exist_ok=False)
    log=out/'requests.jsonl'
    url=f'http://127.0.0.1:{args.port}/v1/chat/completions'
    reader=Reader('1',url,c,log)
    reader.http=transfer.LongAnswer(reader.http)
    judge=Judge(url,base.image,log)
    root=ROOT/c['capture']
    def thumb(t):
        if not 0<=t<=reader.end:raise ValueError('Frame outside prefix')
        with Image.open(root/f'{t:04d}.png') as im:
            return np.asarray(im.convert('RGB').resize((48,36),Image.Resampling.BOX),dtype=np.float32)

    def ask(ids,t,job,prompt,context):
        if not 0<=min(ids)<=max(ids)==t<=reader.end:raise ValueError('Noncausal prompt')
        return judge.ask(c,ids,t,job,prompt,context)

    def classify(t,ids):
        if not 0<=min(ids)<=max(ids)==t==reader.end:raise ValueError('Noncausal STOP')
        return stage(c,base.image,url,log,t,ids)

    supervisor=SupportedOnline(c['instruction'],args.expert,args.budget,args.version,ask,classify)
    bank=supervisor.bank
    first=None
    tic=time.monotonic()
    for w in run(reader):
        s,t=w['start'],w['end']
        assert reader.end==t
        prefix=c['actions'][:t]
        needed=set(sample_frames(prefix,s,t))
        images={i:read_front(root,i,i in needed) for i in range(len(bank.frames),t+1)}
        keys=[i for i,(_,view) in images.items() if view is not None]
        feats=dict(zip(keys,encoder([images[i][1] for i in keys]))) if keys else {}
        def frame(i,embed):
            return images[i][0],feats[i] if embed else None
        result=supervisor.advance(w,prefix[s:t],frame,thumb)
        base.log(out/'decisions.jsonl',result)
        print(result,flush=True)
        if result['alarm'] and first is None:
            first=result
            base.write(out/'first_alarm_context.json',bank.handoff_context())
            if args.until_first:break
    base.write(out/'result.json',dict(version=args.version,expert=args.expert,first=first,
               elapsed=time.monotonic()-tic,finished=cohort.now(),inputs=supervisor.prefix.rows,
               memory=bank.snapshot()))


if __name__=='__main__':
    from support_report import verify
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('input',type=Path)
    cli.add_argument('out',type=Path)
    cli.add_argument('--expert',required=True,choices=('asena','streamvln'))
    cli.add_argument('--port',type=int,required=True)
    cli.add_argument('--version',required=True,choices=list(PANEL))
    cli.add_argument('--budget',type=int,required=True)
    cli.add_argument('--until-first',action='store_true')
    args=cli.parse_args()
    if not 0<args.port<65536 or args.budget<=0:raise ValueError('Invalid port or budget')
    verify()
    evaluate(recording(args.input),args,Encoder())
