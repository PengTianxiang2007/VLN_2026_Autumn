"""One-call transit comparisons. Re-evaluate the route context after an initial mismatch."""
import json
from cohort_night import ROOT,simple,structured
from core.evo_recovery import arrival,structured_replay,route_review
from reuse import previous,replay_ask

CHECK = """
An earlier review suspected a deviation. Recheck the actual route from the beginning through the current view. Does the robot remain on an incompatible route, or is it on a plausible prefix? A missing future action or a temporary look around alone does not establish a deviation. Revise the prior progress if the views contradict it."""
CHANGE = """
Compare the views at start and end of this interval. In fact state what has visibly changed or stayed fixed. Do not repeat a prior claim without checking the new images. A turn or landmark that is still ahead does not establish a deviation."""

def wording(v):
    if v in ('M164','M165'):
        from trail import BREAK,TRACK
        if v=='M164':
            query=BREAK.split(' Answer Yes')[0]+' If yes mark off.'
        else:
            query=TRACK.split(' Answer Yes')[0]+' If no mark off.'
        return '\n'.join(query if line.startswith('In transit compare') else line
            for line in route_review.FOLLOWUP_SYSTEM.splitlines() if not line.startswith('At proposed STOP'))
    return route_review.FOLLOWUP_SYSTEM + (CHECK if v=='M104' else CHANGE)

def prepare(v,m,a,s,t):
    disputed=bool(m['temporal'] and m['temporal'][-1]['verdict']=='off')
    if disputed and v in ('M107','M108'):
        clear=next((r for r in reversed(m['temporal']) if r['verdict']!='off'),None)
        s=clear['end'] if clear else 0
        if v=='M108':
            p=m['progress']
            proof=clear['proof'] if clear else []
            current=None if len(proof)==len(p['goals']) else len(proof)+1
            m=dict(m,progress=dict(p,proof=proof,current=current))
    ids,data=structured.review_input(m,a,s,t,False)
    recheck=v in ('M103','M104') and disputed
    if recheck:
        ids=simple.route_views(a,t)
        if v=='M104':
            for key in ('last_fact','evidence'):data['prior'].pop(key)
    return ids,data,(v=='M104' and disputed) or (v in ('M105','M164','M165') and 'prior' in data)

def run(v,phase,port,g,k,c,log,m):
    assert g=='open' and phase in ('dev','screen','larger','confirm')
    old=previous('M39','confirm',g,k)
    a=c['actions'];folder=ROOT/c['capture']
    joint=structured_replay.reader('M39',port,folder,log)
    altered=structured_replay.qwen(port,folder,log,system=wording(v),schema=route_review.FOLLOWUP_SCHEMA)
    def endpoint(text,ids,question,ctx):
        ref=old[-1]
        assert text==c['instruction'] and question==simple.WHOLE
        assert ids==ref['ids'] and ref['context']==ctx
        print(json.dumps(dict(ref,cached='same_terminal')),file=log,flush=True)
        return ref['margin']
    for i,(s,t,stop) in enumerate(simple.checkpoints(a)):
        if stop:
            assert m['temporal']
            yield arrival.terminal(m,a,s,t,endpoint,'M39')
            continue
        ids,data,changed=prepare(v,m,a[:t],s,t)
        ref=old[i]
        ask=altered if changed else joint
        if phase!='confirm' and not changed and ref['data']==data and ref['frames']==ids:
            ask=replay_ask([ref],log)
        answer=ask(ids,data)
        event=data
        if s!=data['start']:
            event=dict(data,start=s,executed=''.join('SFLR'[j] for j in a[s:t]))
        yield structured.update(m,ids,event,answer,a[:t])
