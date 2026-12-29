"""Bind the existing FP8 engine to two fixed intervals, in a separate process and output tree."""
import sys
from pathlib import Path
from intervals import CLOCKS

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
OFFLINE=OUT/'offline'
FP8=HERE.with_name('run_20261227_qwen4_fp8_01')
PREVIOUS=OUT.with_name(FP8.name)
LIVE=HERE.with_name('run_20261227_qwen4_live_01')
LIVE_OUT=OUT.with_name(LIVE.name)
GGUF=HERE.with_name('run_20261227_qwen4_gguf_01')
BF16=HERE.with_name('run_20261227_qwen4_m192_01')
sys.path.insert(0,str(FP8))
import replay as engine
import dispatch as pool
from replay import load, save, utc, digest

# The original verifier still checks the locked hashes before adding the new window counts.
original=engine.inputs
def inputs():
    assert digest(HERE/'inputs.sha.json')==digest(FP8/'inputs.sha.json')
    tasks=original()
    for c in tasks:
        for name,clock in CLOCKS.items():
            c[name]=len(list(clock(c['actions'])))
    return tasks

engine.HERE,engine.OUT,engine.CLOCKS,engine.inputs=HERE,OFFLINE,CLOCKS,inputs
assert pool.OUT==PREVIOUS and pool.HERE==FP8

def ready():
    for experiment in (BF16,FP8,GGUF):
        path=OUT.with_name(experiment.name)/'status.json'
        info=load(path)
        if info['phase']!='complete' or info['completed']!={'adaptive':500,'fixed10':500}:
            return False
        if not (experiment/'paired.csv').is_file():return False
    online=load(LIVE_OUT/'status.json')
    return (online['phase']=='complete' and online['completed']=={
        k:{'adaptive':60,'fixed10':60} for k in ('fp8','gguf')}
        and (LIVE/'comparison.csv').exists() and load(LIVE/'comparison.json')['paired']==120)
