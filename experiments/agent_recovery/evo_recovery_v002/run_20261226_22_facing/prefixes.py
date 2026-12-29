"""Only the labels and trajectory fields available before any post-alarm execution."""
import argparse
from collections import Counter
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
PRIOR=HERE.parent/'run_20261226_12_resume'
sys.path[:0]=[str(PRIOR),str(ROOT)]
from run import groups,STAGES,path,checkpoint,read
from core.evo_continuation.reentry import letters
from scripts.evo_workers import save,digest


def inputs(part):
    entries=[(k,e) for k,ids in enumerate(groups()) for e in ids if (k<2)==(part=='dev')]
    assert len(entries)==(97 if part=='dev' else 200)
    assert checkpoint(2).is_file() and all((path(k,e)/'scored.json').exists() for k,e in entries)
    return entries


def causal(s):
    assert s['seed']==100 and s['budget']==500
    if not s['anchor']:return None
    t=s['steps']
    b=s['anchor']['frame']
    rewind=letters(s['anchor']['actions'])
    assert 'F' in rewind and 0<b<t and 0<len(rewind)<=min(52,499-t)
    actions=rewind[:rewind.rindex('F')+1]
    return dict(eid=s['eid'],block=s['block'],t=t,b=b,instruction=s['instruction'],
                before=s['prefix_actions'],fingerprint=s['prefix'],correction=actions,deleted=len(rewind)-len(actions))


def main():
    p=argparse.ArgumentParser()
    p.add_argument('part',choices=['dev','eval'])
    args=p.parse_args()
    entries=inputs(args.part)
    data=[]
    for k,e in entries:
        s=read(path(k,e)/'scored.json')
        assert (s['eid'],s['block'])==(e,STAGES[k])
        r=causal(s)
        if r:data.append(r)
    dest=OUT/args.part
    dest.mkdir(exist_ok=True,parents=True)
    out=dest/'prefixes.json'
    if out.exists():assert read(out)==data
    else:save(out,data)
    print(len(data),dict(Counter(q['block'] for q in data)),dict(Counter(q['deleted'] for q in data)),digest(out))

if __name__=='__main__':main()
