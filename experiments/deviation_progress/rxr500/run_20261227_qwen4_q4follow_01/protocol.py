"""Route the verified Q4 backend to the two fixed protocols without any FP8 service."""
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
Q4=HERE.with_name('run_20261227_qwen4_gguf_01')
AB=HERE.with_name('run_20261227_qwen4_ablation_01')
INTERVALS=HERE.with_name('run_20261227_qwen4_intervals_01')
LIVE=HERE.with_name('run_20261227_qwen4_q4live40_01')
PRIOR=OUT.with_name(LIVE.name)
sys.path.insert(0,str(Q4))
import settings as q
from settings import replay,load,save,utc,digest
sys.path.extend([str(AB),str(INTERVALS)])
from ablated import ARMS,AblationCase
from intervals import fixed
from functools import partial
PROTOCOLS={'no_memory':{'no_memory':replay.fixed10},'ablation':{a:replay.fixed10 for a in ARMS},'offline':{'fixed15':partial(fixed,period=15)},'offline5':{'fixed5':partial(fixed,period=5)}}
def bind(phase):
    assert phase in PROTOCOLS
    frozen=q.verify()
    assert q.MODEL.name=='Qwen4-35B-A3B-UD-Q4_K_M'
    assert digest(HERE/'inputs.sha.json')==digest(Q4/'inputs.sha.json')
    q.HERE=replay.HERE=HERE
    q.OUT=replay.OUT=OUT/phase
    replay.CLOCKS=PROTOCOLS[phase]
    if phase=='ablation':q.Case=AblationCase
    if phase=='no_memory':
        from no_memory import NoMemoryCase
        q.Case=NoMemoryCase
    def verified():
        tasks=replay.inputs()
        assert tasks==frozen
        if phase in ('offline','offline5'):
            for c in tasks:
                for arm,clock in replay.CLOCKS.items():
                    c[arm]=sum(1 for _ in clock(c['actions']))
        assert len(list(q.jobs(tasks)))==500*len(replay.CLOCKS)
        return tasks
    q.verify=verified
    return verified()
