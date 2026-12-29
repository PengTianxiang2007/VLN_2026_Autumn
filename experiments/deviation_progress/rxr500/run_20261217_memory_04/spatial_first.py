"""M38 compares the same question and fields as M29, putting proof after observation."""
from core.evo_recovery import structured,structured_replay
from forecast import FIELDS,CONTINUE

def schema(first,progress_before_judgment=False):
    tail=['forks','proof','fact','evidence','verdict'] if progress_before_judgment else ['forks','fact','evidence','verdict','proof']
    keys=(['cuts'] if first else [])+tail
    return structured.obj(**{k:FIELDS[k] for k in keys})

def session(port,folder,log,progress_before_judgment=False):
    readers=[structured_replay.qwen(port,folder,log,system=prompt,schema=schema(i,progress_before_judgment))
             for i,prompt in enumerate((CONTINUE,structured.SYSTEM))]
    return lambda ids,data:readers['words' in data](ids,data)

def compare(phase,port,g,k,c,log,memory,folder):
    import json
    from core.evo_recovery import simple,arrival
    from reuse import previous
    assert phase in ('dev','screen','larger')
    ref=previous('M39',phase,g,k)[-1]
    def stop(text,ids,question,ctx):
        assert text==c['instruction'] and question==simple.WHOLE
        assert ref['ids']==ids and ref['context']==ctx
        print(json.dumps(dict(ref,cached='same_stop')),file=log,flush=True)
        return ref['margin']
    reader=session(port,folder,log,progress_before_judgment=True)
    return arrival.monitor(memory,c['actions'],reader,stop,'M39')
