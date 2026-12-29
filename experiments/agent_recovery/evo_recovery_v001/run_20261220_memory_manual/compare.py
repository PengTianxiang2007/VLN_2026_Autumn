"""Paired comparison on the same scored episode IDs only."""
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[3]/'outputs'/'agent_recovery'/'evo_recovery_v001'/'t2_harness'
BASE={'opennav100':'run_20261219_stream_t2_codebot_sol_high_02b',
      'extra200':'run_20261220_memory300_full'}

def load(folder):
    row=json.loads((folder/'result.json').read_text())
    assert folder.name=='episode-'+str(row['episode_id'])
    return int(row['success'])

for cohort,reference in BASE.items():
    ids=(HERE/(cohort+('_all' if cohort=='extra200' else '')+'.txt')).read_text().split()
    prev={i:load(OUT/reference/'episodes'/('episode-'+i)) for i in ids}
    done={}
    for p in OUT.glob(HERE.name+'_'+cohort+'_*/episodes/episode-*/scored.json'):
        i=p.parent.name[8:]
        assert i in prev and i not in done
        done[i]=load(p.parent)
    print(cohort,'reference',sum(prev.values()),'/',len(ids),'completed',len(done))
    if done:
        print('paired wins',sum(done.values()),'previous wins',sum(prev[i] for i in done),
              'gained',sum(done[i]>prev[i] for i in done),'lost',sum(done[i]<prev[i] for i in done))
