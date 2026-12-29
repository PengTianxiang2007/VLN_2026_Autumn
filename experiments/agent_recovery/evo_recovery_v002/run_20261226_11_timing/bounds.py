"""Describe the cost and reachability of simple choices among offered anchors."""
from collections import defaultdict
import csv
from pathlib import Path
from statistics import mean
import json

HERE=Path(__file__).resolve().parent
groups=defaultdict(list)
with (HERE/'options.csv').open() as f:
    for r in csv.DictReader(f):
        if float(r['dt'])>1:groups[(r['kind'],r['eid'])].append(r)
out={}
for kind in ('first','alarm'):
    pool=[v for (k,e),v in groups.items() if k==kind]
    block={'available_after_frame0':sum(any(int(a['anchor'])>0 and int(a['corrected']) for a in q) for q in pool)}
    for label,fn in (('oldest',min),('most_recent',max)):
        choices=[fn(v,key=lambda x:int(x['anchor'])) for v in pool]
        block[label]=dict(n=len(choices),corrected=sum(int(r['corrected']) for r in choices),
                       mean_steps=mean(int(r['moves']) for r in choices),observed_anchor=sum(float(r['anchor_error'])<=.5 for r in choices),
                       start=sum(int(r['anchor'])==0 for r in choices),successful_nonzero=sum(
                        int(r['corrected']) and int(r['anchor'])>0 for r in choices),
                       mean_route_advancement=mean(float(r['advance']) for r in choices))
    out[kind]=block
(HERE/'bounds.json').write_text(json.dumps(out,indent=1)+'\n')
