"""Supervise new RGB recordings in prefix order using one frozen memory policy."""
import argparse,json,time
from pathlib import Path
import numpy as np
from PIL import Image
from freeze import check
from sources import ROOT,now
from engine import Reader,run
from inputs import base,transfer
from probe import Judge
from stage import stage
from replay_one import recording
from adapter import SpatialMonitor
from detector import PANEL,PRIMARY,annotate,can_change,detect
from inquiry import Gate,query
from extract import Encoder,sample_frames,read_front


def local_delta(actions,start,t,thumbnail):
    """Only the immediate before/after views of the last attempted forward."""
    last=next((j for j in range(t-1,start-1,-1) if actions[j]==1),None)
    if last is None:return None
    delta=float(np.abs(thumbnail(last+1)-thumbnail(last)).mean())
    # A sentinel for v106's field. No historic thumbnail index is maintained.
    return dict(t=t,view=last+1,delta=round(delta,3),revisit=255,anchor=None)


class Supervisor:
    def __init__(self,text,parent,version,ask,classify,budget=500):
        self.policy=PANEL[version]
        self.monitor=SpatialMonitor(text,parent,ask,classify,budget=budget)
        self.gate=Gate()
        self.rows=[]
        self.ask=ask

    @property
    def memory(self):
        return self.monitor.memory

    def advance(self,window,executed,image,thumbnail):
        s,t=window['start'],window['end']
        actions=self.monitor.base.front.actions+list(executed)
        rep=local_delta(actions,s,t,thumbnail)
        r=self.monitor.advance(window,list(executed),image,rep)
        annotate(r,self.rows,actions)
        r['eligible']=self.gate.due(r)
        r['extra']=None
        if can_change(r,self.policy):
            ids,prompt,ctx=query(r,self.memory.visits,self.memory.clauses,actions,self.policy.prompt)
            r['extra']=self.ask(ids,t,'end' if r['stop'] else 'motion',prompt,ctx)
        d=detect(r,self.policy)
        self.rows.append(r)
        if d['alarm'] or d['wide']:
            self.memory.event(t,'alarm' if d['alarm'] else 'review',visit=r['visit'],
                              active=r['active'],evidence=r['frames'],reason=d['reason'])
        return dict(t=t,proposed_stop=r['stop'],**d)


def supervise(c,out,expert,version,url,encoder,until_first=False):
    parent=check()['parent'][expert]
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
    def ask(ids,t,name,prompt,ctx):
        assert 0<=min(ids)<=max(ids)==t<=reader.end
        return judge.ask(c,ids,t,name,prompt,ctx)
    def classify(t,ids):
        assert max(ids)==t==reader.end
        return stage(c,base.image,url,log,t,ids)
    detector=Supervisor(c['instruction'],parent,version,ask,classify)
    start=time.monotonic()
    decisions=[]
    first=None
    for w in run(reader):
        s,t=w['start'],w['end']
        assert t==reader.end
        prefix=c['actions'][:t]
        selected=set(sample_frames(prefix,s,t))
        data={i:read_front(root,i,i in selected) for i in range(len(detector.memory.frames),t+1)}
        frames=[i for i,v in data.items() if v[1] is not None]
        features=dict(zip(frames,encoder([data[i][1] for i in frames]))) if frames else {}
        def image(i,need):
            assert i<=t
            return data[i][0],features[i] if need else None
        d=detector.advance(w,prefix[s:],image,thumb)
        decisions.append(d)
        print(json.dumps(d),flush=True)
        if d['alarm'] and first is None:
            first=d
            base.write(out/'first_alarm_context.json',detector.memory.handoff_context())
            if until_first:break
    result=dict(expert=expert,version=version,first=first,decisions=decisions,records=detector.rows,
                memory=detector.memory.snapshot(),elapsed=time.monotonic()-start,ended=now())
    base.write(out/'result.json',result)
    print(json.dumps(dict(first_alarm=first,elapsed=result['elapsed'])))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',type=Path,help='JSON with capture folder, actions and instruction')
    parser.add_argument('destination',type=Path,help='New result directory')
    parser.add_argument('--expert',required=True,choices=['asena','streamvln'])
    parser.add_argument('--version',choices=list(PANEL),default=PRIMARY)
    parser.add_argument('--port',type=int,required=True)
    parser.add_argument('--until-first',action='store_true')
    args=parser.parse_args()
    if not 0<args.port<65536:raise ValueError('Invalid local port')
    url=f'http://127.0.0.1:{args.port}/v1/chat/completions'
    supervise(recording(args.input),args.destination,args.expert,args.version,url,Encoder(),args.until_first)
