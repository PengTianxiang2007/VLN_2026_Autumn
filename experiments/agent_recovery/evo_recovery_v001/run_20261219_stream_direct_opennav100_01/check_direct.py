"""Small offline check of the control change. This does not contact an agent or score a route."""
from contextlib import nullcontext
from types import SimpleNamespace as NS
from pathlib import Path
from time import perf_counter
import direct as policy

def check(move):
    events=[]
    def event(kind,**detail):
        events.append(kind)
    t=NS(root=Path('.'),frame=5,left=50,start=perf_counter(),event=event,rows=[],image=str)
    old=NS(close=lambda:events.append('closed_old'))
    new=NS(close=lambda:events.append('closed_new'))
    def predict(session,tag):
        assert session is new and tag=='native'
        events.append('prediction')
        return dict(instruction='Stop by the sofa.',actions=['stop'])
    def fresh(instruction,history,trace):
        assert trace is t and not history and instruction=='Stop by the sofa.'
        events.append('fresh')
        return new
    def commit(actor,action,source):
        assert actor=='external' and action=='right'
        t.frame+=1
        t.left-=1
        events.append('moved')
    ep=NS(trace=t,session=old,version=policy.SolEpisode.version,decisions=[],takeovers=0,probes=0,
          _prefix=lambda x:'prefix',_boundary=lambda *a:None,_commit=commit,_predict=predict,
          cfg=NS(max_moves=24),expert=NS(open=fresh,isolate=nullcontext),
          monitor=NS(moved=lambda action:None,memory=dict(temporal=[],progress=dict(
            instruction='Find the sofa.',goals=[],proof=[]))))
    def rpc(folder,prompt,specs,dispatch,done,**kwargs):
        assert ep.takeovers==1 and events==['takeover']
        assert [s['name'] for s in specs]==['observe','memory','move','handoff']
        assert not done()
        for tool,args in [('probe',{}),('handoff',dict(choice='A'))]:
            try:
                dispatch(tool,args)
            except ValueError:
                pass
            else:
                raise AssertionError('Probe or continuation available')
        dispatch('observe',dict(frames=[5]))
        if move:
            dispatch('move',dict(frame=5,actions='R',expect='sofa in view'))
        assert 'prediction' not in events
        dispatch('handoff',dict(frame=t.frame,evidence=t.frame,instruction='Stop by the sofa.',
                                target='Stop',reason='sofa visible'))
        assert done()
    policy.base.run_codex=rpc
    plan=dict(proposal_id='P0',actions=['forward'],instruction='Find the sofa.')
    locked=dict(observed_at=5,decided_at=5)
    chosen=policy.SolEpisode._decide(ep,plan,[],locked)
    assert chosen['actions']==['stop'] and ep.session is new
    assert ep.takeovers==1 and events.count('prediction')==events.count('closed_old')==1
    record=ep.decisions[0]
    assert record['option']==('E' if move else 'C')
    assert record['handoff_at']==5+int(move) and len(record['moves'])==int(move)
    print('OK',record['option'],events)

for move in (False,True):
    check(move)
