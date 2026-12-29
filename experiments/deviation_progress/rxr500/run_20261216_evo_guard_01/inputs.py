"""Causal replay inputs. Native labels are loaded separately at scoring time."""
import sys
from plan import HERE,ROOT,OUT,read,now,sha
SECOND=HERE.parents[1]/'opennav100/run_20261216_evo_transfer_02'
sys.path.insert(0,str(SECOND))
import setup_paths as sp
from reconcile import alarms
from engine import windows,base
from run_rxr import load_rgb
import transfer
def examples(group):
    if group=='dev':
        cases={c['key']:c for c,p in sp.dev()}
        assert len(cases)==200
        return cases,base.image,sp.OUT/'dev'
    if group in ('a','b'):
        previous=transfer.D
        transfer.D=sp.FIRST if group=='a' else sp.HERE
        try:items,index=transfer.reserve_inputs()
        finally:transfer.D=previous
        return {c['key']:c for c in items},load_rgb(index),(sp.OUT if group=='a' else sp.TARGET)/'test'
    if group=='final':
        items=read(OUT/'front.json')
        assert len(items)==150
        return {c['key']:c for c in items},base.image,OUT/'base'
    raise ValueError(group)
