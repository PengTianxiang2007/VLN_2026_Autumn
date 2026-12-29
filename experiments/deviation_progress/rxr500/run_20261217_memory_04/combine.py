"""A factorial comparison, no model calls. The endpoint request does not read earlier verdicts."""
import json,sys,time
from cohort_night import panel,OUT,HERE,simple,structured,sources
from reuse import previous,replay_ask
from last_leg import last_leg
from landing import terminal
from forecast import monitor

PARENTS={'M33':('M29','M22'),'M34':('M30','M22'),'M39':('M29','M35'),
         'M40':('M38','M22'),'M41':('M38','M35'),
         'M43':('M42','M22'),'M44':('M42','M35')}

def compose(v,phase):
    assert phase in ('dev','screen','larger')
    base,method=PARENTS[v]
    dest=OUT/(v+'_'+phase)
    dest.mkdir(exist_ok=True)
    for g,k,c in panel(phase):
        p=dest/(g+'_'+k)
        if (p/'result.json').exists():continue
        logs=previous(base,phase,g,k)
        end=previous(method,phase,g,k)[-1]
        assert len(logs)==len(list(simple.checkpoints(c['actions'])))
        memory=structured.new_memory(c['instruction']);memory['capture']=c['capture']
        p.mkdir(exist_ok=True)
        with (p/'requests.jsonl').open('w') as log:
            read=replay_ask(logs,log)
            def endpoint(text,ids,prompt,ctx):
                assert prompt==simple.WHOLE and text==c['instruction']
                assert ctx==end['context'] and ids==end['ids']
                print(json.dumps(dict(end,cached='approach')),file=log)
                return end['margin']
            def finish(m,actions,start,t,ask):
                return terminal(m,actions,start,t,ask,anchors=False,selector=last_leg if method=='M35' else None)
            rows=list(monitor(memory,c['actions'],read,endpoint,finish=finish))
        assert len(rows)==len(logs)
        result=dict(memory=memory,seconds=0,version=v,expert=sources.expert(k))
        (p/'result.json').write_text(json.dumps(result,ensure_ascii=False))
    print(v,phase,len(panel(phase)))
if __name__=='__main__':
    for ph in sys.argv[2:]:compose(sys.argv[1],ph)
