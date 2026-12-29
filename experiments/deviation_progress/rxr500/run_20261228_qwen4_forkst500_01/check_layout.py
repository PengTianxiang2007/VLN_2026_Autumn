"""Replay cached baseline answers in RAM to isolate the memory layout change."""
import io
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from experiment import HERE, OUT, G, q, tag, load, replay, digest, ROOT
from core.evo_recovery.m192_memory import history, junctions

# Rebuild detector state with the same answers. No images, servers or model requests.
def cached(c):
    folder=OUT.with_name(G.name)/'fixed10'/tag(c)
    result=load(folder/'result.json')
    calls=[load(folder/f'call-{i:04d}.json') for i in range(result['calls'])]
    return c,result,calls

def main():
    tasks=q.verify()
    lock=load(G/'provisional_fixed10.json')
    assert all(digest(ROOT/k)==h for k,h in lock['source_files'].items())
    counts=Counter()
    with ThreadPoolExecutor(6) as pool:
        for c,old,records in pool.map(cached,tasks):
            case=replay.Case('fixed10',c,OUT/'no_output')
            case.records=records
            case.lock=io.StringIO()
            # advance() compares every rebuilt input (kind, frames and data)
            # against the old request before it processes that saved answer.
            captured=[]
            with patch.object(replay,'save',lambda p,data: captured.append(data)):
                assert case.advance()
            new,=captured
            assert all(new[k]==old[k] for k in ('model','sha','seed','arm','first','early','calls','checks'))
            assert history(new['memory'])==history(old['memory'])
            assert junctions(new['memory'])==junctions(old['memory'])
            assert new['memory']['progress']==old['memory']['progress']
            counts.update(r['input']['kind'] for r in records)
    result=dict(trajectories=len(tasks),matched_inputs=sum(counts.values()),by_kind=counts,
                same_alarms=True,same_memory_contents=True,model_calls_made=0)
    assert len(tasks)==500 and sum(counts.values())==4673
    (HERE/'memory_layout_check.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)

if __name__=='__main__':main()
