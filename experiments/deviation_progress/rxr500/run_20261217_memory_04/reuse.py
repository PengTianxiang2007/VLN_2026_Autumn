"""Re-run the frozen policy one observation at a time with its original question log."""
import json
from cohort_night import OUT,ROOT,structured,simple
from trials import records
from core.evo_recovery import structured_replay,simple_replay,arrival
import endpoint_exp

def previous(base,phase,g,k):
    if base=='M16' and phase in ('dev','screen'):
        return records(phase=='dev',g,k)
    p=OUT/(base+'_'+phase)/(g+'_'+k)/'requests.jsonl'
    return [json.loads(x) for x in p.read_text().splitlines()]

def replay_ask(logs,log):
    it=iter(logs)
    def ask(ids,data):
        r=next(it)
        assert r['data']==data and r['frames']==ids
        print(json.dumps(dict(r,cached='transit'),ensure_ascii=False),file=log,flush=True)
        return r['answer']
    return ask

def compare(version,phase,port,g,k,c,log,memory):
    folder=ROOT/c['capture']
    actions=c['actions']
    ask=replay_ask(previous('M16',phase,g,k),log)
    judge=simple_replay.qwen(port,folder,log)
    for start,end,stop in simple.checkpoints(actions):
        if stop and memory['temporal']:
            if version=='M37':
                import reject
                yield reject.terminal(memory,actions,start,end,judge)
            elif version in ('M32','M35'):
                from last_leg import last_leg
                import landing
                from batch import get_cached
                # M22 only differs in its visual selection, so matched STOP calls can be shared.
                z=previous('M22',phase,g,k)[-1]
                def exact(text,ids,question,context):
                    assert question==simple.WHOLE and text==c['instruction']
                    if z['ids']==ids and z['context']==context:
                        print(json.dumps(dict(z,cached='approach')),file=log,flush=True)
                        return z['margin']
                    if ids==simple.route_views(actions,end):
                        return get_cached(g,k,c,log)(text,ids,question,context)
                    return judge(text,ids,question,context)
                yield landing.terminal(memory,actions,start,end,exact,selector=last_leg if version=='M35' else None)
            elif version in ('M26','M27','M28'):
                import stop_context
                yield stop_context.terminal(memory,actions,start,end,port,folder,log,judge,version)
            else:
                yield endpoint_exp.terminal(memory,actions,start,end,judge,version)
        else:
            ids,data=structured.review_input(memory,actions,start,end,stop)
            x=ask(ids,data)
            yield structured.update(memory,ids,data,x,actions[:end])
