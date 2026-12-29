"""Compare on one running service. Never consult earlier experiments' answers."""
import json
from cohort_night import ROOT,OUT,simple
from core.evo_recovery import structured_replay,simple_replay,arrival
from reuse import previous,replay_ask


def retain_prefix(version,phase,g,k,log,ask):
    """After an interrupted generation, keep earlier successful calls for this recording."""
    failed=sorted((OUT/(version+'_'+phase)).glob(g+'_'+k+'.partial-*/requests.jsonl'))
    if not failed:return ask
    earlier={}
    for line in failed[-1].read_text().splitlines():
        row=json.loads(line)
        if isinstance(row.get('data'),dict) and 'end' in row['data']:
            earlier[row['data']['end']]=row
    def run(ids,data):
        prev=earlier.get(data['end'])
        if prev is None:return ask(ids,data)
        assert prev['frames']==ids and prev['data']==data
        print(json.dumps(dict(prev,resumed=True),ensure_ascii=False),file=log,flush=True)
        return prev['answer']
    return run


def fresh(version,phase,port,g,k,c,log,memory):
    assert (phase,g) in (('heldF','F'),('confirm','open'))
    actions=c['actions']
    folder=ROOT/c['capture']

    def earlier(parent):
        path=OUT/(parent+'_'+phase)/(g+'_'+k)
        r=json.loads((path/'result.json').read_text())
        assert r['version']==parent and r['memory']['capture']==c['capture']
        assert r['memory']['progress']['instruction']==c['instruction']
        return previous(parent,phase,g,k)

    import interval_replay
    api=interval_replay.runtime
    if version in api.BINARY_END:
        return interval_replay.base(phase,port,g,k,c,log,memory,earlier,version)
    method,_,mask=version.partition('-')
    if method in api.VERSIONS:
        parent='M181' if method=='M189' else 'M190'
        return interval_replay.apply(phase,port,g,k,c,log,memory,earlier,parent,mask or None,method)

    if version=='M13-simple':
        m=dict(instruction=c['instruction'],timeline=memory['temporal'])
        return simple.monitor(m,actions,simple_replay.qwen(port,folder,log))

    if version.startswith('M39-') and phase=='confirm':
        from consult import run
        return run('M39',version[4:],phase,port,g,k,c,log,memory,folder,None)

    def endpoint(text,ids,question,context):
        assert text==c['instruction'] and question==simple.WHOLE
        ref=earlier('M13-simple')[-1]
        assert ref['context']==context and ref['end']==ids[-1]
        if ref['ids']==ids:
            print(json.dumps(dict(ref,cached='same_run_stop')),file=log,flush=True)
            return ref['margin']
        assert version=='M39'
        return simple_replay.qwen(port,folder,log)(text,ids,question,context)

    if version=='M16':
        read=structured_replay.reader('M16',port,folder,log)
    elif version=='M29':
        # M29 and M39 use the same structured review. Only their STOP views differ.
        first=replay_ask(earlier('M16')[:1],log)
        follow=structured_replay.reader('M39',port,folder,log)
        def read(ids,data):
            return (first if 'words' in data else follow)(ids,data)
    elif version=='M119':
        read=replay_ask(earlier('M29'),log)
        end=arrival.make_judge(version,port,folder,log)
        return arrival.monitor(memory,actions,read,end,version)
    elif version=='M39':
        read=replay_ask(earlier('M29'),log)
    else:
        raise ValueError(version)
    if version in ('M16','M29'):
        read=retain_prefix(version,phase,g,k,log,read)
    return arrival.monitor(memory,actions,read,endpoint,'M39' if version=='M39' else 'M16')
