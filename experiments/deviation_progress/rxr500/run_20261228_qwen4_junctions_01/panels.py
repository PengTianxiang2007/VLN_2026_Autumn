"""Offline contact sheets. Model workers do not import this module."""
import json,sys,random
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
OLD=OUT.with_name('run_20261228_qwen4_noforks500_01')/'full/no_forks'
sys.path.insert(0,str(HERE.with_name('run_20261228_qwen4_forks_01')))
import review
review.OUT=OUT
def get_windows(tags,folder=OLD):
    for tag in sorted(tags):
        data=review.load(folder/tag/'result.json')
        for i,row in enumerate(data['memory']['spatiotemporal']):
            if row['stop'] and i:continue
            yield tag,dict(start=row['start'],end=row['end'],executed=row['executed'],views=row['views'],forks=[])
if __name__=='__main__':
    part,name,limit,size=sys.argv[1:]
    tags=review.load(HERE/'split.json')[part]
    items=list(get_windows(tags))
    n=int(limit)
    if n>0:
        items=random.Random(20261228).sample(items,n)
    review.sheet(name,items,int(size))
