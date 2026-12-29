"""Read original goal wording or its recorded witness, individually, at the proposed stop."""
import json
from core.evo_recovery import simple,simple_replay
from cohort_night import ROOT
from reuse import previous,replay_ask
from last_leg import last_leg
import forecast,landing

def show_goal(m,actions,start,end):
    p=m['progress']
    views=last_leg(m,actions,start,end)
    if p['current'] is None and p['proof']:
        t=p['proof'][-1]
        if t not in views:
            if len(views)==8:
                # Replace the closest interior timestamp, preserving both endpoints.
                views.remove(min(views[1:-1],key=lambda j:abs(j-t)))
            views=sorted([*views,t])
    return views

def end_context(p,ctx):
    return ctx+'\nFinal part of the original instruction (requirements, not observations): '+' '.join(p['goals'][-2:])

def final_leg(m,actions,start,end):
    from endpoint_exp import approach
    p=m['progress']
    i=len(p['goals'])-2
    if 0<=i<len(p['proof']):
        return approach(actions,p['proof'][i],end)
    return last_leg(m,actions,start,end)

def review(version,phase,port,g,k,c,log,m):
    assert phase in ('dev','screen','larger')
    source=previous('M39',phase,g,k)
    base=replay_ask(source,log)
    judge=simple_replay.qwen(port,ROOT/c['capture'],log)
    def terminal(memory,actions,start,end,unused):
        def ask(txt,ids,prompt,ctx):
            assert prompt==simple.WHOLE and txt==c['instruction']
            if version=='M45':
                ctx=end_context(memory['progress'],ctx)
            elif version=='M48':
                ctx+=' Judge where the camera stands in the final view. Earlier views may show another instance or a place that has since been left behind.'
            z=source[-1]
            if z['ids']==ids and z['context']==ctx:
                print(json.dumps(dict(z,cached='identical_final')),file=log,flush=True)
                return z['margin']
            return judge(txt,ids,prompt,ctx)
        selector={'M46':show_goal,'M47':final_leg}.get(version,last_leg)
        return landing.terminal(memory,actions,start,end,ask,selector=selector)
    return forecast.monitor(m,c['actions'],base,None,finish=terminal)
