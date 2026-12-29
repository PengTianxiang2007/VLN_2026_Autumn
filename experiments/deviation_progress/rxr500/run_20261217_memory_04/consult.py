"""Controlled changes to consultation. Written state, checkpoint budget and STOP policy stay fixed."""
import json
from core.evo_recovery import arrival,structured,simple,structured_replay,route_review
from reuse import previous,replay_ask

def input_for(memory,actions,start,end,mode):
    view=memory
    if mode in ('no_fork','none'):view=dict(view,spatial=[])
    if mode in ('no_proof','none'):
        view=dict(view,progress=dict(view['progress'],proof=[]))
    frames,data=structured.review_input(view,actions,start,end,False)
    if mode in ('frames_only','none'):
        data.pop('prior',None)
    elif 'prior' in data and mode!='no_fork':
        omitted={'no_note':['last_fact','evidence'],'no_fork':['latest_fork'],'no_proof':['proof','current']}
        for field in omitted[mode]:data['prior'].pop(field)
    return frames,data

def question(base,port,folder,log):
    if base=='M16':
        return structured_replay.qwen(port,folder,log)
    if base=='M39':
        return structured_replay.reader('M39',port,folder,log)
    if base=='M29':
        import forecast
        return forecast.session('M29',port,folder,log)
    if base=='M38':
        import spatial_first
        return spatial_first.session(port,folder,log)
    raise KeyError(base)

def run(base,mode,phase,port,g,k,c,log,memory,folder,stop):
    assert phase in ('dev','screen','larger','confirm')
    actions=c['actions']
    reader=question(base,port,folder,log)
    old=previous(base,phase,g,k)
    if base=='M39':
        def stop(text,ids,question,context):
            ref=old[-1]
            assert question==simple.WHOLE and text==c['instruction']
            assert ref['ids']==ids and ref['context']==context
            print(json.dumps(dict(ref,cached='unchanged_stop')),file=log,flush=True)
            return ref['margin']
    for i,(start,end,terminal) in enumerate(simple.checkpoints(actions)):
        if terminal and memory['temporal']:
            yield arrival.terminal(memory,actions,start,end,stop,'M39' if base=='M39' else 'M16')
        else:
            assert not terminal
            ids,data=input_for(memory,actions,start,end,mode)
            # Reuse only exact questions, with the same prompt and schema.
            ref=old[i]
            ask=replay_ask([ref],log) if data==ref['data'] and ids==ref['frames'] else reader
            answer=ask(ids,data)
            yield structured.update(memory,ids,data,answer,actions[:end])
