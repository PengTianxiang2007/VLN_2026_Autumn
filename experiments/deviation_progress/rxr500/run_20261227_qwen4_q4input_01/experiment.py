"""Use the calibrated GGUF engine, native M192 state machine and fixed10 trace protocol."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
G=HERE.with_name('run_20261227_qwen4_gguf_01')
PREVIOUS=OUT.with_name('run_20261227_qwen4_q4follow_01')
sys.path.insert(0,str(G))
import settings as q
from settings import replay,save,load,digest,utc
from inputs_only import TextCase,VERSIONS
SPLIT=HERE/'split.json'
assert digest(SPLIT)=='6d14db6475647576429d600785d366096266c1574c38b092c07467268a00518e'
panels=load(SPLIT)['panels']
def tag(t):return t['group']+'_'+t['key']
TRIALS={'dev':list('ABC'),'dev2':list('DEF'),'dev3':list('GH')}
def bind(phase):
    assert load(PREVIOUS/'last/status.json')['phase']=='complete'
    assert load(PREVIOUS/'status.json')['phase']==load(PREVIOUS/'no_memory/status.json')['phase']=='complete'
    lock=G/'provisional_fixed10.json'
    assert digest(lock)==load(HERE.parents[1]/'current_best.json')['q4_provisional']['sha256']
    cohort=q.verify()
    assert q.MODEL.name==load(lock)['model'] and all(digest(ROOT/k)==v for k,v in load(lock)['sha256'].items())
    assert phase in (*TRIALS,'diagnostic','validation','validation2','full','full2')
    if phase=='diagnostic':
        VERSIONS['control']={}
        profiles=['control','D']
    elif phase in TRIALS:
        profiles=TRIALS[phase]
    else:
        second=phase in ('validation2','full2')
        chosen=load(HERE/('candidate2.json' if second else 'candidate.json'))
        if second:assert chosen['continuity_code']==digest(HERE/'continuity.py')
        assert chosen['input_code']==digest(HERE/'inputs_only.py') and chosen['split']==digest(SPLIT)
        profiles=[chosen['variant']]
        prior=chosen['round'] if phase.startswith('validation') else ('validation2' if second else 'validation')
        assert load(OUT/prior/'status.json')['phase']=='complete'
        assert load(HERE/prior/'summary.json')[profiles[0]]['all']['passed']
    split='dev' if phase in TRIALS or phase=='diagnostic' else phase.rstrip('2')
    tags=set(panels[split]) if split!='full' else set().union(*map(set,panels.values()))
    # Retain the original interleaved order. Do not read any prior Q4 calls or answers.
    tasks=[c for arm,c,_ in q.jobs(cohort) if arm=='fixed10' and tag(c) in tags]
    assert len(tasks)==len(tags)==dict(dev=40,validation=160,full=500)[split]
    root=OUT/phase
    def jobs(rows):
        for c in rows:
            for name in profiles:yield 'fixed10',c,root/name/tag(c)
    q.HERE=HERE
    q.OUT=root
    q.Case=TextCase
    if phase=='diagnostic':
        from matched_prefix import FrozenPrefix
        q.Case=FrozenPrefix
    if phase in ('dev3','validation2','full2'):
        from continuity import ContinuityCase
        q.Case=ContinuityCase
    q.jobs=jobs
    q.verify=lambda:tasks
    replay.CLOCKS={'fixed10':replay.fixed10}
    return profiles,tasks
