"""Single-recording frozen M-series supervisor. No simulation, recovery or learning."""
import argparse
import json
import time
from pathlib import Path
from PIL import Image
import numpy as np
from context_api import base,cohort,ROOT,ask as ask_place
from engine import Reader,run
from inputs import transfer
from probe import Judge
from stage import stage
from replay_one import recording
from extract import Encoder,sample_frames,read_front
from policy_runtime import Online
from panel import PRIMARY,ALL


def evaluate(c,out,expert,version,budget,url,encoder,until_first=False):
    out.mkdir(parents=True,exist_ok=False)
    log=out/'requests.jsonl'
    reader=Reader('1',url,c,log)
    reader.http=transfer.LongAnswer(reader.http)
    judge=Judge(url,base.image,log)
    root=ROOT/c['capture']
    def thumb(j):
        assert 0<=j<=reader.end
        with Image.open(root/f'{j:04d}.png') as im:
            return np.asarray(im.convert('RGB').resize((48,36),Image.Resampling.BOX),dtype=np.float32)

    def ask(ids,t,job,prompt,context):
        assert 0<=min(ids)<=max(ids)==t<=reader.end
        return judge.ask(c,ids,t,job,prompt,context)

    def classify(t,ids):
        assert max(ids)==t==reader.end
        return stage(c,base.image,url,log,t,ids)

    def spatial(req):
        def fetch(j):
            if not 0<=j<=reader.end:raise ValueError('Future image')
            return base.image(root/f'{j:04d}.png')
        result=ask_place(url,fetch,req)
        base.log(log,dict(job='memory',end=reader.end,**result))
        return result

    supervisor=Online(c['instruction'],expert,budget,version,ask,classify,spatial)
    tic=time.monotonic()
    first=None
    for w in run(reader):
        s,t=w['start'],w['end']
        assert t==reader.end
        prefix=c['actions'][:t]
        selected=set(sample_frames(prefix,s,t))
        images={i:read_front(root,i,i in selected) for i in range(len(supervisor.bank.frames),t+1)}
        keys=[i for i,item in images.items() if item[1] is not None]
        feats=dict(zip(keys,encoder([images[i][1] for i in keys]))) if keys else {}
        def get_view(i,need):
            assert i<=t
            return images[i][0],feats[i] if need else None
        decision=supervisor.advance(w,prefix[s:],get_view,thumb)
        base.log(out/'decisions.jsonl',decision)
        print(json.dumps(decision),flush=True)
        if decision['alarm'] and not first:
            first=decision
            base.write(out/'first_alarm_context.json',supervisor.bank.handoff_context())
            if until_first:break
    elapsed=time.monotonic()-tic
    result=dict(version=version,expert=expert,first=first,elapsed=elapsed,finished=cohort.now(),
                inputs=supervisor.prefix.rows,memory=supervisor.bank.snapshot())
    base.write(out/'result.json',result)
    print(json.dumps(dict(first_alarm=first,seconds=elapsed)))


if __name__=='__main__':
    from lock_panel import check
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('input',type=Path,help='Recording JSON with capture (folder), instruction, actions')
    cli.add_argument('out',type=Path,help='Fresh directory for results')
    cli.add_argument('--version',choices=list(ALL),default=PRIMARY)
    cli.add_argument('--expert',required=True,choices=['asena','streamvln'])
    cli.add_argument('--budget',type=int,required=True,help='Native action budget, not the recorded length')
    cli.add_argument('--port',type=int,required=True,help='Port of local frozen Qwen endpoint')
    cli.add_argument('--until-first',action='store_true')
    a=cli.parse_args()
    check()
    if not 0<a.port<65536 or not a.budget>0:raise ValueError('Invalid port or budget')
    url=f'http://127.0.0.1:{a.port}/v1/chat/completions'
    evaluate(recording(a.input),a.out,a.expert,a.version,a.budget,url,Encoder(),a.until_first)
