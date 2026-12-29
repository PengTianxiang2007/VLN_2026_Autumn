"""Verified disjoint union of the locked candidate's development, validation and remaining cases."""
import csv
import json
from experiment import HERE, OUT, G, digest, load, fingerprint, tag
from evaluate import summarize

c=load(HERE/'candidate.json')
v=c['variant']
assert fingerprint(v)==c['text_sha256'] and digest(HERE/'split.json')==c['split_sha256']
rows=[]
for phase in (c['phase'],'validation','full'):
    s = load(OUT/phase/'status.json')
    assert s['phase']=='complete' and v in s['completed']
    src = OUT/phase/s['source']/'codex'/'workspace'/HERE.parents[3].name/HERE.relative_to(HERE.parents[3])
    import runpy, hashlib
    frozen=runpy.run_path(str(src/'prompts.py'))['VARIANTS'][v]
    assert hashlib.sha256(frozen.encode()).hexdigest()==c['text_sha256']
    for r in csv.DictReader((HERE/phase/'paired.csv').open()):
        if r['variant'] in ('original',v):
            rows.append(dict(phase=phase,**r))
keys = {tag(r) for r in csv.DictReader((G/'paired.csv').open())}
assert len(keys)==500 and len(rows)==1000 and {(r['tag'],r['variant']) for r in rows}=={(t,a) for t in keys for a in ('original',v)}
with (HERE/'paired.csv').open('w') as out:
    w=csv.DictWriter(out,fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
report={}
for group in ['all','open','F','outside_dev']:
    report[group]={}
    for a in ['original',v]:
        subset=[r for r in rows if r['variant']==a and (group=='all' or r['tag'].startswith(group+'_') or (group=='outside_dev' and r['phase']!=c['phase']))]
        report[group][a]=summarize([{k:x for k,x in r.items() if k!='phase'} for r in subset])
(HERE/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
print(report['all'])
