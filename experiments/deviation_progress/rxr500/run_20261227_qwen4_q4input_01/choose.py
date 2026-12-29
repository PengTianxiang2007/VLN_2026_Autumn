"""Freeze a qualifying input after development. No large-split rows are inspected here."""
from experiment import HERE,OUT,TRIALS,digest,SPLIT,load,utc,VERSIONS
import json
choices=[]
for phase,names in TRIALS.items():
    assert load(OUT/phase/'status.json')['phase']=='complete'
    metrics=load(HERE/phase/'summary.json')
    for name in names:
        v=metrics[name]['all']
        assert v['n']==40
        if v['passed']:choices.append((v['alarm_fp']['current'],-v['alarm_tp']['current'],name,phase))
if not choices:raise SystemExit('No input profile passed development.')
fp,neg_tp,name,phase=min(choices)
file=HERE/'candidate.json'
candidate=dict(variant=name,round=phase,dev_fp=fp,dev_tp=-neg_tp,split=digest(SPLIT),
               input_code=digest(HERE/'inputs_only.py'),messages=VERSIONS[name],locked=utc())
with file.open('x') as f:json.dump(candidate,f,ensure_ascii=False,indent=2);f.write('\n')
print(name,phase,fp,-neg_tp,candidate['input_code'])
