"""Identity, protocol and output locations for the live experiment."""
import csv
import hashlib
import json
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BASE = ROOT.parents[2]
RUN_ROOT = ROOT / 'outputs' / HERE.relative_to(ROOT/'experiments')
INTERVALS = os.environ.get('Q4_LIVE_PROFILE','standard')=='intervals'
MODELS = {'fp8':'Qwen4-35B-A3B-FP8','gguf':'Qwen4-35B-A3B-UD-Q4_K_M'}
INT_DIR = HERE.with_name('run_20261227_qwen4_intervals_01')
INT_OUT = RUN_ROOT.with_name(INT_DIR.name)
ORIGINAL_LIVE = RUN_ROOT
if INTERVALS:
    MODELS = {'fp8':MODELS['fp8']}
    RUN_ROOT = INT_OUT/'online'
VARIANT = os.environ.get('Q4_LIVE_VARIANT','fp8')
MODEL = MODELS[VARIANT]
OUT = RUN_ROOT / VARIANT
SCORES = INT_DIR/'online' if INTERVALS else HERE/VARIANT
GGUF = HERE.with_name('run_20261227_qwen4_gguf_01')
OFF = HERE.with_name('run_20261227_qwen4_m192_01')
PRIOR = ORIGINAL_LIVE.with_name(OFF.name)
OLD = HERE.with_name('run_20261217_memory_04')
sys.path[:0] = [str(ROOT), str(OFF)]
from prepare import fixed10, load, digest
from core.evo_recovery import simple
CLOCKS = dict(adaptive=simple.checkpoints, fixed10=fixed10)
if INTERVALS:
    sys.path.append(str(INT_DIR))
    from intervals import CLOCKS
EXPERTS = dict(asena='asenavln', streamvln='streamvln')
DATASETS = dict(open='opennav100', F='rxr')

def utc():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())

def write(p, obj):
    tmp = p.with_name('.'+p.name+str(os.getpid())+'.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False)+'\n')
    tmp.replace(p)

PANEL={'open':12,'F':18}
PER_EXPERT=sum(PANEL.values())
PER_ARM=PER_EXPERT*len(EXPERTS)

def baselines():
    result = {}
    for name in ['confirm_pairs.csv','rxr_pairs.csv']:
        with (OLD/name).open() as f:
            for row in csv.DictReader(f):
                tag = row['group']+'_'+row['key']
                assert tag not in result
                result[tag] = row
    assert len(result)==500
    return result

def balanced_panel(rows,old):
    """Same instructions for both experts. Balance each expert within each dataset."""
    sample=[]
    for group,count in PANEL.items():
        assert count%2==0
        pairs={}
        for c in rows:
            if c['group']==group:
                pairs.setdefault(c['episode'],{})[c['expert']]=c
        ordered=sorted(pairs,key=lambda e:hashlib.sha256(f'100/{group}/{e}'.encode()).hexdigest())
        buckets={(a,b):[] for a in (0,1) for b in (0,1)}
        for rank,eid in enumerate(ordered):
            pair=pairs[eid]
            assert set(pair)==set(EXPERTS)
            outcome=tuple(int(old[pair[e]['tag']]['success']) for e in EXPERTS)
            buckets[outcome].append(rank)
        # Balanced margins imply equal counts of (1,1)/(0,0) and (1,0)/(0,1).
        # Use the lowest original hash ranks, independent of all detector results.
        candidates=[]
        for mixed in range(count//2+1):
            selected=[]
            for (a,b),ranks in buckets.items():
                quota=mixed if a!=b else count//2-mixed
                selected.extend(ranks[:quota])
            if len(selected)==count:
                candidates.append(sorted(selected))
        chosen=min(candidates,key=lambda ranks:(sum(r>=count for r in ranks),sum(ranks),ranks))
        for rank in chosen:
            pair=pairs[ordered[rank]]
            sample.extend(pair[e] for e in EXPERTS)
        for expert in EXPERTS:
            subset=[c for c in sample if c['group']==group and c['expert']==expert]
            assert len(subset)==count
            assert sum(int(old[c['tag']]['success']) for c in subset)==count//2
    return sample

def prepare():
    from replay import inputs
    old = baselines()
    rows = []
    for c in inputs():
        tag = c['group']+'_'+c['key']
        b = old[tag]
        assert c['expert']==b['expert']
        rows.append(dict(tag=tag, group=c['group'], expert=c['expert'], episode=b['episode'],
                         instruction=c['instruction'], scene=b['scene']))
    assert len({(c['group'],c['expert'],c['episode']) for c in rows})==500
    for g,n in [('open',100),('F',150)]:
        a,b = [{c['episode']:c['instruction'] for c in rows if c['group']==g and c['expert']==e} for e in EXPERTS]
        assert len(a)==n and a==b
    p = HERE/'tasks.json'
    if p.exists(): assert load(p)==rows
    else: write(p,rows)
    print('tasks',len(rows),digest(p))

    sample=balanced_panel(rows,old)
    assert len(sample)==PER_ARM
    path=HERE/'panel60.json'
    if path.exists():assert load(path)==sample
    else:write(path,sample)
    print('online per clock',len(sample),digest(path))

def tasks():
    sample=load(HERE/'panel60.json')
    assert len(sample)==len({c['tag'] for c in sample})==PER_ARM
    for expert in EXPERTS:
        assert all(sum(c['expert']==expert and c['group']==g for c in sample)==n for g,n in PANEL.items())
    return sample

def settled(arm,c,key=VARIANT):
    return RUN_ROOT/key/arm/c['tag']/'final.json'

if __name__=='__main__': prepare()

# The 40-episode Q4 timing run gets separate model instances and output roots.
if os.environ.get('Q4_LIVE_PROFILE') in ('q4live40','q4live15','q4live5'):
    lane=os.environ['Q4_LIVE_EXPERT']
    assert VARIANT=='gguf' and lane in EXPERTS
    SCORES=HERE.with_name('run_20261227_qwen4_q4live40_01')
    RUN_ROOT=ORIGINAL_LIVE.with_name(SCORES.name)/lane
    OUT=RUN_ROOT/VARIANT
    CLOCKS={'fixed10':fixed10}
    if os.environ['Q4_LIVE_PROFILE'] in ('q4live15','q4live5'):
        from functools import partial
        sys.path.append(str(INT_DIR))
        from intervals import fixed
        period=5 if os.environ['Q4_LIVE_PROFILE']=='q4live5' else 15
        CLOCKS={f'fixed{period}':partial(fixed,period=period)}
        RUN_ROOT=ORIGINAL_LIVE.with_name('run_20261227_qwen4_q4follow_01')/('online5' if period==5 else 'online')/lane
        OUT=RUN_ROOT/VARIANT
    PER_ARM=PER_EXPERT=20
    def tasks():
        rows=[c for c in load(SCORES/'panel40.json') if c['expert']==lane]
        assert len(rows)==len({c['tag'] for c in rows})==PER_ARM
        return rows
