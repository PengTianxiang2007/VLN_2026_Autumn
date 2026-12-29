"""Replay matched questions in the same service round; never import outcomes."""
import json
from functools import partial
from cohort_night import OUT,ROOT
from core.evo_recovery import arrival,structured_replay,simple
from reuse import previous,replay_ask
from core.evo_recovery import route_review_interval as runtime


def stage_log(k):
    matches=[OUT/('confirm-stage_'+p)/(k+'.json') for p in ('dev','screen','larger')]
    path,=[p for p in matches if p.is_file()]
    return json.loads(path.read_text())


def base(phase,port,g,k,c,log,m,earlier,version):
    from fresh_replay import retain_prefix
    first=replay_ask(earlier('M29')[:1],log)
    read=runtime.reader(port,ROOT/c['capture'],log,first=first)
    read=retain_prefix(version,phase,g,k,log,read)
    def final(text,ids,question,context):
        assert text==c['instruction'] and question==simple.WHOLE
        r=earlier('M39')[-1]
        assert r['ids']==ids and r['context']==context
        print(json.dumps(dict(r,cached='same_stop')),file=log,flush=True)
        return r['margin']
    def terminal(memory,actions,s,t):
        return arrival.terminal(memory,actions,s,t,final,'M39')
    return runtime.monitor(m,c['actions'],read,terminal,prepare=runtime.input_for(version))


def apply(phase,port,g,k,c,log,m,earlier,parent,mask=None,version=None):
    assert (phase,g) in (('confirm','open'),('heldF','F'))
    version=version or runtime.VERSION
    assert parent==('M181' if version=='M189' else 'M190')
    read=replay_ask(earlier(parent),log)
    prepare=runtime.input_for(version)
    if mask:
        from fresh_replay import retain_prefix
        assert phase=='confirm' and mask in ('no_note','no_fork','no_proof','none')
        read,prepare=withheld(port,c,log,earlier(parent),mask,prepare)
        read=retain_prefix(version+'-'+mask,phase,g,k,log,read)
    def whole(ids,data):
        r=earlier('M39')[-1]
        assert data=='Instruction: '+c['instruction']+'\n'+r['context']
        assert ids==r['ids'] and r['answer'] in ('Yes','No')
        return dict(r,frames=ids,data=data,cached='same_whole')
    def approach(ids,data):
        return dict(earlier('M119')[-1],cached='same_approach')
    if phase=='confirm':
        def stage(ids,data):
            return dict(stage_log(k),cached='same_stage')
    else:
        ask=structured_replay.prediction(port,ROOT/c['capture'],runtime.STAGE,
                                         labels={32:'A',33:'B',34:'C',35:'D'})
        def stage(ids,data):
            # Same stage prompt, state, expert, recorded images and frozen service.
            # Study order may differ from the order in which results are displayed.
            for other in ('M189','M191','M192'):
                if other==version or not (OUT/(other+'_'+phase)/(g+'_'+k)/'result.json').exists():
                    continue
                z=earlier(other)[-1]['parts'][0]
                if z['data']==data and z['frames']==ids:
                    assert z['answer'] in ('A','B','C','D')
                    return dict(z,cached='same_stage')
            return ask(ids,data)
    final=partial(runtime.finish,log=log,whole=whole if version in runtime.WITH_CONFLICT_CHECK else None,
                  stage=stage,approach=approach)
    return runtime.monitor(m,c['actions'],read,final,prepare=prepare)


def withheld(port,c,log,base,mode,make_input):
    """Keep the original bank for logging. Expose only permitted entries to the VLM."""
    full=runtime.reader(port,ROOT/c['capture'],log)
    archived=iter(base)
    def prepare(m,actions,s,t):
        view=dict(m)
        if mode in ('no_note','none'):
            seq=m['temporal']
            view['temporal']=[*seq[:-1],dict(seq[-1],fact='',evidence=None)]
        if mode in ('no_fork','none'):
            view['spatial']=[]
        if mode in ('no_proof','none'):
            view['progress']=dict(m['progress'],proof=[],current=1)
        return make_input(view,actions,s,t)
    def read(ids,data):
        ref=next(archived)
        if ref['data']==data and ref['frames']==ids:
            return replay_ask([ref],log)(ids,data)
        return full(ids,data)
    return read,prepare
