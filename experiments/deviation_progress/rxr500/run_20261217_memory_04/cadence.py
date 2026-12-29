"""A direct cadence control. At most one call if a proposed STOP coincides."""
from core.evo_recovery import structured,simple,arrival

def regular(actions):
    previous=0
    for end in range(len(actions)+1):
        if end<len(actions) and actions[end]==0:
            yield previous,end,True
            return
        if end-previous==10:
            yield previous,end,False
            previous=end

def schedule(v,actions):
    if v=='M49':
        return direct(actions)
    return regular(actions) if v=='M31' else simple.checkpoints(actions)

def direct(actions):
    previous=0
    for end in range(len(actions)+1):
        if end<len(actions) and actions[end]==0:
            yield previous,end,True
            return
        if end-previous>=18 or actions[previous:end].count(1)>=10:
            yield previous,end,False
            previous=end

def compare(phase,port,g,k,c,log,memory,folder):
    import json
    from core.evo_recovery import structured_replay
    from reuse import previous,replay_ask
    assert phase in ('dev','screen','larger')
    actions=c['actions']
    source=previous('M39',phase,g,k)
    past={z['data']['end']:z for z in source if 'data' in z}
    reader=structured_replay.reader('M39',port,folder,log)
    def final(text,ids,question,ctx):
        z=source[-1]
        assert text==c['instruction'] and question==simple.WHOLE
        assert z['ids']==ids and z['context']==ctx
        print(json.dumps(dict(z,cached='same_stop')),file=log,flush=True)
        return z['margin']
    for start,end,terminal in direct(actions):
        if terminal and memory['temporal']:
            yield arrival.terminal(memory,actions,start,end,final,'M39')
            continue
        ids,data=structured.review_input(memory,actions,start,end,terminal)
        ref=past.get(end,{})
        ask=replay_ask([ref],log) if ref.get('data')==data and ref.get('frames')==ids else reader
        row=structured.update(memory,ids,data,ask(ids,data),actions[:end])
        if terminal:
            memory['progress']['arrival']=dict(frame=end,verdict=row['verdict'],views=ids)
        yield row

def monitor(memory,actions,ask,stop):
    for start,end,terminal in regular(actions):
        if terminal and memory['temporal']:
            yield arrival.terminal(memory,actions,start,end,stop,'M16')
        else:
            ids,data=structured.review_input(memory,actions,start,end,terminal)
            row=structured.update(memory,ids,data,ask(ids,data),actions[:end])
            if terminal:memory['progress']['arrival']=dict(frame=end,verdict=row['verdict'],views=ids)
            yield row
