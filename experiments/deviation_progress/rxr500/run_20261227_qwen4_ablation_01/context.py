"""Use the verified FP8 engine and task lock, with two module-specific Case implementations."""
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
OFFLINE=OUT
FP8=HERE.with_name('run_20261227_qwen4_fp8_01')
PREVIOUS=OUT.with_name(FP8.name)
INTERVALS=HERE.with_name('run_20261227_qwen4_intervals_01')
PRIOR=OUT.with_name(INTERVALS.name)
sys.path.insert(0,str(FP8))
import replay as engine
import dispatch as pool
from replay import load, save, utc, digest, fixed10
from ablated import ARMS, AblationCase

CLOCKS={arm:fixed10 for arm in ARMS}
engine.HERE,engine.OUT,engine.CLOCKS,engine.Case=HERE,OUT,CLOCKS,AblationCase
assert pool.OUT==PREVIOUS and pool.HERE==FP8

def inputs():
    assert digest(HERE/'inputs.sha.json')==digest(FP8/'inputs.sha.json')
    return engine.inputs()

def ready():
    s=load(PRIOR/'status.json')
    return (s['phase']=='complete' and s['offline']==dict(fixed14=500,fixed18=500)
            and s['online']==dict(fixed14=60,fixed18=60)
            and (INTERVALS/'timing_comparison.csv').is_file()
            and load(PREVIOUS/'status.json')['phase']=='complete' and (FP8/'paired.csv').is_file())
