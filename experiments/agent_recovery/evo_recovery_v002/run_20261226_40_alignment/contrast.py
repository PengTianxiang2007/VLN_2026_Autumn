"""Pair the reset prompt RNG at both headings. Only schedule missing physical trials."""
from pathlib import Path
import sys
from collections import Counter
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
BASE=HERE.parent
FACE=BASE/'run_20261226_22_facing'
RERUN=BASE/'run_20261226_29_arc_eval'
START=OUT.parent/FACE.name
ARC=OUT.parent/RERUN.name
sys.path[:0]=[str(FACE),str(BASE),str(ROOT)]
from prefixes import inputs,causal,path,STAGES
from core.evo_continuation.reentry import letters
from scripts.evo_workers import digest,save,utc
from paired import read


def folder(part,e):
    return START/part/'episodes'/('episode-'+e)


def allocate():
    OUT.mkdir(parents=True,exist_ok=True)
    assert digest(ARC/'decisions.json')==read(ARC/'decisions.stamp')['sha']
    newer={d['eid']:d for d in read(ARC/'sources.json')}
    cases=[]
    for part in ('dev','eval'):
        for k,e in inputs(part):
            s=read(path(k,e)/'scored.json')
            r=causal(s)
            if not r:continue
            assert r['eid']==e and r['block']==STAGES[k] and (folder(part,e)/'scored.json').exists()
            full=letters(s['anchor']['actions'])
            assert r['correction']==full.rstrip('LR')
            same=full==r['correction']
            if part=='eval':
                h=newer[e]['source']['initial']
                assert h==('22_V' if same else 'new_'+str(len(full)))
                src='22_V' if same else '29_'+h
            else:src='22_V' if same else '40_V'
            tasks=(['B'] if not same else [])+(['V'] if src=='40_V' else [])
            r.update(part=part,arrival=r['correction'],correction=full,source=src,plans=tasks)
            cases.append(r)
    assert len(cases)==len({r['eid'] for r in cases})==79
    dst=OUT/'cases.json'
    if dst.is_file():assert read(dst)==cases
    else:save(dst,cases)
    print('aligned',len(cases),digest(dst),Counter(s for r in cases for s in r['plans']))


if __name__=='__main__':allocate()
