"""Resume the same causal monitor across checkpoints, with no mixing of label and JSON decoders."""
from phases import *

class Pause(Exception):pass
def replay(t,port,phase):
    g,k,c=t
    root=sub(t)
    if (root/'result.json').exists():return
    actions=c['actions']
    memory=structured.new_memory(c['instruction'])
    memory['capture']=c['capture']
    logs=[]
    def read(ids,data):
        if not logs:
            rec=get(root/'initial.json')
        else:
            schema=runtime.followup_schema(len(data['goals']))
            rec=query(t,port,'seg_'+str(data['end']),runtime.SEGMENT,ids,data,
                      schema=schema,fixed_spacing=runtime.FIXED_SPACING)
        assert rec['frames']==ids and rec['data']==data
        logs.append(rec)
        return rec['answer']
    def finish(m,a,s,end):
        if phase=='transit':raise Pause
        def approach(ids,data):
            if phase=='stop':raise Pause
            return query(t,port,'approach',route_review_stop.SYSTEM,ids,data,schema=route_review_stop.SCHEMA)
        def stage(ids,data):
            return query(t,port,'stage',runtime.STAGE,ids,data,labels={32:'A',33:'B',34:'C',35:'D'})
        stream=io.StringIO()
        row=runtime.finish(m,a,s,end,log=stream,whole=None,stage=stage,approach=approach)
        logs.append(json.loads(stream.getvalue()))
        return row
    try:
        rows=list(runtime.monitor(memory,actions,read,finish,prepare=runtime.input_for('M192')))
    except Pause:
        return
    assert [(r['start'],r['end'],r['stop']) for r in rows]==list(simple.checkpoints(actions))
    assert len(logs)==len(rows) and rows==memory['temporal']
    first=next((r for r in rows if r['alarm']),None)
    r=dict(version='M192',expert=sources.expert(k),read=True,first=first,memory=memory,
           elapsed=sum(x['seconds']for l in logs for x in l.get('parts',[l])))
    (root/'requests.jsonl').write_text(''.join(json.dumps(l,ensure_ascii=False)+'\n' for l in logs))
    put(root/'result.json',r)

if __name__=='__main__':
    port,n=int(sys.argv[1]),int(sys.argv[2])
    assert len(list(PANEL.glob('*/initial.json')))==600
    for phase in (sys.argv[3:] or ['transit','stop','approach']):
        runphase(phase,port,n,partial(replay,phase=phase))
    if phase=='approach':assert len(list(PANEL.glob('*/result.json')))==600

