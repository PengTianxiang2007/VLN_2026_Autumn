"""CPU-only adapter regression, no GPU, no writes to the evaluation queue."""
import json, socket, tempfile, threading
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from PIL import Image
from common import CLOCKS,PRIOR,load
from runner import LiveEpisode,Reader,summarize,ACTIONS
from detector import request

def check():
    c=load(Path(__file__).with_name('tasks.json'))[0]
    spec=load(PRIOR/'inputs.json')[0]
    assert c['tag']=='open_asena-432'
    stop_frame=spec['actions'].index(0)
    cfg=SimpleNamespace(mode='online',max_interventions=0,max_moves=0,seed=100,budget=500)
    class Expert:
        name,options='asenavln',('B','C')
        isolate=staticmethod(nullcontext)
        def open(self,instruction,*args):
            session=Expert()
            session.instruction=instruction
            return session
        def fingerprint(self):return self.instruction
        def propose(self,obs,i):
            if i==second:arrived.set()
            if self.instruction=='Continue to the door.':
                action='forward' if i<stop_frame+10 else 'stop'
            else:
                action=ACTIONS[spec['actions'][i]]
            return dict(actions=[action],instruction=self.instruction,frames=[i],generated=True,stop_source='native')
        def close(self):pass
    class World:
        instruction=c['instruction']+' '
        obs=env=None
        def reset(self):self.done=False
        def step(self,a):
            if a==0:assert reviewed.is_set(),'Committed STOP before its final answer'
            self.done=a==0
        def image(self):return Image.new('RGB',(8,8))
        def score(self):return dict(episode_id=c['episode'],scene=c['scene'],success=0,spl=0.)
    cases=[(arm,False) for arm in CLOCKS]
    if 'fixed10' in CLOCKS:cases.append(('fixed10',True))
    for arm,recover in cases:
        cfg.max_interventions=int(recover)
        second=list(CLOCKS[arm](spec['actions']))[1][1]
        arrived=threading.Event()
        reviewed=threading.Event()
        records=[load(f) for f in sorted((PRIOR/arm/c['tag']).glob('call-*.json'))]
        if recover:
            assert records[-1]['answer']['assessment']=='substantial'
            records.extend([
                dict(job='review',answer=dict(fact='door ahead',evidence=stop_frame,goal=3,kind='route',
                     test='reach doorway',resume='Continue to the door.',reference=-1)),
                dict(job='choose',answer=dict(cue='door ahead',evidence=stop_frame,valid=True,
                     choice='C',effect='approach doorway')),
                dict(job='stage',answer='B')])
        with tempfile.TemporaryDirectory(dir='/tmp') as scratch,tempfile.TemporaryDirectory(dir='/tmp') as d:
            path=d+'/q'
            with socket.socket(socket.AF_UNIX) as sock:
                sock.settimeout(8)
                sock.bind(path)
                sock.listen()
                def server():
                    for r in records:
                        conn,_=sock.accept()
                        with conn,conn.makefile('rb') as f:
                            q=json.loads(f.readline())
                            if 'input' in r:
                                assert {k:q[k] for k in ('kind','frames','data')}==r['input']
                            else:
                                assert q['kind']==r['job']
                            request(q,Path(scratch))
                            if q['kind']=='initial':
                                assert arrived.wait(5),'Expert blocked before next window'
                                threading.Event().wait(.05)
                            if r is records[-1]:reviewed.set()
                            conn.sendall((json.dumps(dict(answer=r['answer'],tokens=r.get('tokens',1),engine_s=0))+'\n').encode())
                thread=threading.Thread(target=server,daemon=True)
                thread.start()
                trial=LiveEpisode(Path(scratch),World(),Expert(),Reader(path),None,cfg,checkpoints=CLOCKS[arm])
                row=trial.run()
                thread.join(10)
                events=list(map(json.loads,(Path(scratch)/'events.jsonl').read_text().splitlines()))
                stops=[r for r in events if r['kind']=='review' and r['stop']]
                assert all(r['end']==r['decided_at'] for r in stops)
                assert stops[-1]['end']==row['steps']-1
                if recover:
                    assert row['takeovers']==1 and row['decisions'][0]['discarded']==['stop']
                    assert [(r['end'],r['verdict']) for r in stops]==[(stop_frame,'off'),(stop_frame+10,'ok')]
                    print('STOP withdrawn, resumed and rechecked',arm)
                    continue
                result=summarize(trial,row,c,arm)
                assert result['calls']==len(records)
                assert result['expert_waits']>=1 and result['expert_wait_s']>.02
                waits=[r for r in events if r['kind']=='review' and r['barrier']]
                assert waits[0]['decided_at']==second and waits[0]['barrier']=='next_window'
                print('parallel wait verified',arm,second)
                print('adapter',arm,result['checks'],result['calls'],result['takeovers'])
if __name__=='__main__':check()
