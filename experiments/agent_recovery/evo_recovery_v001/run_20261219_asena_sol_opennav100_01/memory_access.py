"""Measure existing memory reads only. This observational table is not an ablation."""
from pathlib import Path
import json
from score import OUT, HERE, write_csv, read
from breakdown import PREVIOUS

rows=[]
for model,root in [('streamvln',PREVIOUS),('asenavln',OUT)]:
    for h in sorted(root.glob('episodes/*/alarm-*/try-*/context.jsonl')):
        folder=h.parents[2]
        result=read(folder/'result.json')
        calls=[r for r in map(json.loads,h.read_text().splitlines()) if 'tool' in r and 'error' not in r]
        rows.append(dict(expert=model,episode=result['episode_id'],seed=result['seed'],review=h.parents[1].name,
            attempt=h.parent.name,read_memory=sum(r['tool']=='memory' for r in calls),
            default_observe=sum(r['tool']=='observe' and r['arguments'].get('frames')==[] for r in calls),
            selected_observe=sum(r['tool']=='observe' and bool(r['arguments'].get('frames')) for r in calls)))
    cases=[r for r in rows if r['expert']==model]
    assert len(cases)==read(root/'summary.json')['sessions']
    print(model,len(cases),sum(bool(r['default_observe']) for r in cases),sum(bool(r['read_memory']) for r in cases),
          len({r['episode'] for r in cases if r['read_memory']}),sum(r['read_memory'] for r in cases))
write_csv(HERE/'memory_access.csv',rows)
