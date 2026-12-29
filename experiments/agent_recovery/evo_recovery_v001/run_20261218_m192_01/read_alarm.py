"""Inspect alarm disagreements on development prefixes, no navigation or post-alarm input."""
from replay import HERE, OUT
import sys, os, json
from types import SimpleNamespace
from core.evo_recovery.m192_client import LocalReader
from core.evo_recovery.m192_control import Recovery

key=sys.argv[1]
expert, eid=key.split('-')
assert eid in (HERE/'pilot.txt').read_text().split()
folder=OUT/('native-'+expert)/('episode-'+eid)
trace=SimpleNamespace(rows=[])
m=json.loads((OUT/'frozen'/key/'result.json').read_text())
trace.frame=m['first']['end']
trace.image=lambda i:folder/'rgb'/f'{i:04d}.png'
trace.event=lambda k,**kw:print(k,kw.get('job'),kw.get('answer'),flush=True)
for line in (folder/'events.jsonl').open():
    row=json.loads(line)
    if row['kind']=='observation':
        trace.rows.append(row)
    if row['kind']=='proposal' and row['frame']==trace.frame:
        plan=row['plan']
        break
port=int((OUT/'qwen-01/port').read_text())
with LocalReader(os.environ['P'],port) as client:
    control=Recovery(SimpleNamespace(trace=trace,memory=m['memory']),client,None,0)
    print(control.lock(plan,[]))
