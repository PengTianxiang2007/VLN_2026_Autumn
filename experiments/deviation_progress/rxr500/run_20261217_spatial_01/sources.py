"""Bind the spatial extension to the archived v106 reader, without editing it."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
CONFIRM=HERE.with_name("run_20261216_evo_confirm_01")
sys.path.insert(0,str(CONFIRM))
from cohorts import ROOT,OUT,PREVIOUS_OUT,read,sha,once,now
from evaluate_profiles import verify,events
from inputs import examples
DEST=OUT.with_name(HERE.name)
DATA={'open':OUT/'development','D':PREVIOUS_OUT,'E':OUT}
LABELS={'open':CONFIRM/'checks/cases.csv','D':CONFIRM/'retrospective_D_cases.csv','E':CONFIRM/'paired_cases.csv'}

def fronts(group):
    if group=='open':
        yield from examples('dev')[0].items()
    else:
        for p in sorted((DATA[group]/'rgb').glob('*.json')):
            if p.stem.startswith(('A','S')):yield p.stem,read(p)

def expert(k):
    return 'asena' if k.startswith(('asena-', 'A')) else 'streamvln'

def source(group,key):
    return read(DATA[group]/'json_pass'/(key+'.json'))

sys.path.insert(0,str(ROOT))


def ablated(group,key,records,mode):
    """Replay one of the two reduced stall tests without changing window evidence."""
    if mode not in ('local','off','full'):raise ValueError(mode)
    if mode=='full':return records
    changed=read(DEST/'ablate'/(group+'.json')).get(key,{}).get(mode)
    if not changed:return records
    assert len(records)==len(changed['updated'])
    out=[]
    for r,v in zip(records,changed['updated']):
        assert r['t']==v['t']
        out.append(dict(r,**v))
    return out
