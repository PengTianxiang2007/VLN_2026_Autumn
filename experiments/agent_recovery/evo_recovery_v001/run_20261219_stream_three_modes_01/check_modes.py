"""In-memory dispatcher contract check with no inference or navigation."""
from contextlib import nullcontext
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace as NS
import modes as p

def check(desired):
    calls=[]
    def event(kind,**data):
        calls.append(kind)
    old=NS(close=lambda:calls.append('closed_old'),fingerprint=lambda:'same')
    trace=NS(root=Path('.'),frame=8,left=40,start=perf_counter(),rows=[],event=event,image=str)
    def predict(session,tag):
        assert tag.startswith('P')
        ep.probes+=1
        return dict(instruction=session.command,actions=['forward'])
    def commit(actor,action,proposal_id):
        assert actor=='external' and action=='left'
        trace.frame+=1
        trace.left-=1
    def fresh(command,history,t):
        assert not history and trace is t
        return NS(command=command,close=lambda:calls.append('closed_candidate'))
    ep=NS(trace=trace,session=old,version=p.SolEpisode.version,decisions=[],takeovers=0,probes=0,
          _prefix=lambda x:'prefix',_boundary=lambda *a:None,_commit=commit,_predict=predict,
          cfg=NS(max_moves=24),expert=NS(open=fresh,isolate=nullcontext),
          monitor=NS(moved=lambda a:None,memory=dict(temporal=[],progress=dict(
            instruction='Turn left then stop by the sofa.',goals=[],proof=[]))))
    plan=dict(instruction='Turn left then stop by the sofa.',actions=['left'],proposal_id='N0')
    def rpc(folder,prompt,specs,dispatch,done,**kwargs):
        assert 'same-command restart' not in prompt
        def reject(tool,arg):
            try:
                dispatch(tool,arg)
            except ValueError:
                return
            raise AssertionError(tool)
        dispatch('observe',dict(frames=[8]))
        for bad in ['',plan['instruction'],plan['instruction'].upper()+' !']:
            reject('probe',dict(instruction=bad))
        choice=dispatch('probe',dict(instruction='Stop by the sofa.'))[0]['choice']
        assert ep.takeovers==0 and ep.session is old
        def submit(choice):
            return dict(frame=trace.frame,choice=choice,evidence=trace.frame,target='stop',reason='sofa')
        if desired=='EC':
            dispatch('move',dict(frame=8,actions='L',expect='sofa ahead'))
            for invalid in ['A',choice]:
                reject('handoff',submit(invalid))
            choice=dispatch('probe',dict(instruction='Stop by the sofa.'))[0]['choice']
        dispatch('handoff',submit('A' if desired=='A' else choice))
        assert done()
    p.base.run_codex=rpc
    answer=p.SolEpisode._decide(ep,plan,[],dict(observed_at=8,decided_at=8))
    r=ep.decisions[0]
    option='E'+r['handoff_option'] if r['moves'] else r['option']
    assert option==desired and ep.takeovers==int(desired!='A')
    assert (answer is plan)==(desired=='A') and (ep.session is old)==(desired=='A')
    print('OK',option,len(r['moves']),ep.probes)
for desired in ['A','C','EC']:
    check(desired)
