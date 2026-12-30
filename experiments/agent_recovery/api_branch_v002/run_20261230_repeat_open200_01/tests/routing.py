"""Exercise the real stage harness and handoff checks with local fake model replies."""
from pathlib import Path
import sys,tempfile
from types import SimpleNamespace as NS
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from prepare import ROOT,OUT,read
sys.path.insert(0,str(ROOT))
from repeat import Agent
from core.evo_recovery.branch_recovery import BranchRecovery

prompts=read(OUT/'stream_open100/launch.json')['protocol']['navigation_prompts']
def exercise(verdicts):
    a=Agent(None,prompts,None,'unit')
    history=[];seen=set()
    original=a.api.tools
    a.api.start=lambda tools:'thread-'+str(a.count)
    a.api.release=lambda thread:None
    progress=dict(goals=['Turn right.','Stop near the door.'],instruction='Turn right. Stop near the door.')
    with tempfile.TemporaryDirectory() as d:
        t=NS(root=Path(d),frame=10,left=490,event=lambda *a,**k:None,rows=[])
        def move(action):
            t.frame+=1;t.left-=1;t.rows.append(dict(executed=action))
        for j,(verdict,stages) in enumerate(verdicts,1):
            calls=[]
            folder=t.root/f'alarm-{j:03d}';folder.mkdir()
            r=NS(seen={3,t.frame},frame=t.frame,state={},memory={},progress=progress)
            def turn(thread,parts,stage,folder,callback):
                assert thread=='thread-'+str(j)
                calls.append(stage)
                names=[v['function']['name'] for v in a.api.tools]
                if stage=='review':
                    assert a.api.tools is original
                    return verdict
                forced=stages==['review','execute']
                if stage=='select':
                    assert 'choose_recovery' in names and not forced
                    assert callback('choose_recovery',dict(mode='rewrite',branch='door',reason='visible',fork_frame=-1),'choice')['success']
                if stage=='execute':
                    args=dict(frame=t.frame,aligned=True,at_fork=forced,recovery='Walk to the door.',resume_goal=2,adapted_goal='')
                    if forced:
                        assert 'choose_recovery' not in names
                        assert not callback('handoff',dict(args,fork_frame=3),'no-movement')['success']
                        assert callback('forward',dict(count=1),'move')['success']
                        args.update(frame=t.frame,fork_frame=3)
                        assert not callback('handoff',dict(args,fork_frame=8),'unseen')['success']
                    assert callback('handoff',args,'done')['success']
                return ''
            a.api.turn=turn
            assert a.review(r,t)==verdict
            if verdict!='false_alarm':
                loop=BranchRecovery(r,t,move,verdict=verdict)
                a.recover(loop,folder/'recovery')
                assert loop.result['instruction'].endswith('Stop near the door.')
                assert (loop.choice['mode']=='takeover')==(len(stages)==2)
            assert a.api.tools is original and a.thread is None and calls==stages
            route=read(folder/'routing.json')
            assert route['stages']==stages
            history.append(verdict)
            assert a.confirmed==history.count('deviation')
            print(j,verdict,a.confirmed,'/'.join(calls))
regular=['review','select','execute']
direct=['review','execute']
with patch('core.evo_recovery.codex_branch.image_part',return_value={'image_url':{'url':'fixture'}}), \
     patch.object(BranchRecovery,'_views',lambda self,ids:(self.seen.update(ids) or {},[])):
    exercise([('false_alarm',['review']),('uncertain',regular),('deviation',regular),('false_alarm',['review']),('deviation',direct)])
    exercise([('deviation',regular),('deviation',direct),('deviation',direct)])
    exercise([('deviation',regular),('deviation',direct),('uncertain',regular)])
print('OK')
