"""Select paired OpenNav instructions before inspecting detector outputs. No learned scores."""
from collections import defaultdict
import csv,hashlib,json
from pathlib import Path
here=Path(__file__).resolve().parent
baseline=here.with_name('run_20261227_qwen4_gguf_01')
live=here.with_name('run_20261227_qwen4_live_01')
tasks=json.loads((live/'tasks.json').read_bytes())
old=here.with_name('run_20261217_memory_04')
success={}
for file in ['confirm_pairs.csv','rxr_pairs.csv']:
    with (old/file).open() as f:
        for row in csv.DictReader(f):
            success[row['group']+'_'+row['key']]=int(row['success'])
by_id=defaultdict(dict)
for t in tasks:
    if t['group']=='open':by_id[t['episode']][t['expert']]=t
assert len(by_id)==100 and len({p['asena']['instruction'] for p in by_id.values()})==100
buckets=defaultdict(list)
for key,pair in by_id.items():
    assert pair['asena']['instruction']==pair['streamvln']['instruction']
    label=tuple(success[pair[expert]['tag']] for expert in ['asena','streamvln'])
    buckets[label].append(key)
quota={k:len(v)//5 for k,v in buckets.items()}
for k in sorted(buckets,key=lambda k: (-(len(buckets[k])%5),k))[:20-sum(quota.values())]:
    quota[k]+=1
def rank(e):return hashlib.sha256(f'Q4-input/100/open/{e}'.encode()).hexdigest()
chosen={e for k,ids in buckets.items() for e in sorted(ids,key=rank)[:quota[k]]}
panels={'dev':[],'validation':[],'frozen':[]}
for t in tasks:
    label='frozen' if t['group']=='F' else 'dev' if t['episode'] in chosen else 'validation'
    panels[label].append(t['tag'])
assert list(map(len,panels.values()))==[40,160,300]
assert set().union(*map(set,panels.values()))==set(success) and len(success)==500
result=dict(sampling='paired by instruction ID, stratified on native success tuple, largest remainder, SHA256 Q4-input/100/open/{episode}',panels=panels)
p=here/'split.json'
if p.exists():assert json.loads(p.read_bytes())==result
else:p.write_text(json.dumps(result,indent=2)+'\n')
print('split',hashlib.sha256(p.read_bytes()).hexdigest(),{k:(len(v),quota[k]) for k,v in buckets.items()})
