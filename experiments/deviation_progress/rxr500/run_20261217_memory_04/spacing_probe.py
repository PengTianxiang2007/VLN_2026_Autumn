"""Replay the first truncation with bounded JSON whitespace in a development capture."""
from report import *
from cohort_night import structured,simple
from core.evo_recovery import structured_replay
import interval_runtime as runtime, fcntl,io,json
k='asena-842';g,k,c=next(x for x in panel('screen') if x[1]==k)
m=structured.new_memory(c['instruction'])
a=c['actions']
prev=[json.loads(x) for x in (OUT/'M173_screen'/('open_'+k)/'requests.jsonl').read_text().splitlines()]
for i,(s,t,stop) in enumerate(simple.checkpoints(a)):
 if i==0: ids,data=structured.review_input(m,a[:t],s,t,False)
 else:ids,data=runtime.review_input(m,a[:t],s,t)
 if i==len(prev):break
 z=prev[i]; assert z['frames']==ids and z['data']==data
 raw=z['answer']
 if i:raw=dict(raw,verdict='off' if raw['verdict']=='OFF_ROUTE' else 'ok')
 structured.update(m,ids,dict(data,proposed_stop=False),raw,a[:t])
assert t==62;port=json.loads((OUT/'pilot.json').read_text())['port']
q=structured_replay.prediction(port,ROOT/c['capture'], runtime.SEGMENT, schema=runtime.followup_schema(len(data['goals'])),fixed_spacing=True)
with (OUT/'pilot.lock').open('a') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX)
 try:r=q(ids,data)
 except structured_replay.urllib.error.HTTPError as e:
  print(e.read()[:800]);raise
 print(r['answer'],r['usage'])
