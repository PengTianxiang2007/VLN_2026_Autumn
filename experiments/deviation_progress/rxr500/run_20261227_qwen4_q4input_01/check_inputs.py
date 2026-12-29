"""Check one held-in development history up to STOP. No new inference or scored outputs."""
from experiment import q,bind,load,OUT,G,tag,replay
from inputs_only import TextCase,VERSIONS
from core.evo_recovery.m192_memory import history
from pathlib import Path
import json
def check():
    profiles,rows=bind('dev3')
    root=OUT.with_name(G.name)/'fixed10'
    for t in rows:
        records=[load(p) for p in sorted((root/tag(t)).glob('call-*.json'))]
        if records[-1]['input']['kind']=='approach':break
    else:raise AssertionError('No terminal recheck')
    prior=load(root/tag(t)/'result.json')['memory']
    for profile in profiles:
        inst=q.Case('fixed10',t,OUT/'dev'/profile/tag(t))
        for i in [0,1,len(records)-2,len(records)-1]:
            inst.records=records[:i]
            assert not inst.advance() and inst.pending==records[i]['input']
            before,s1=replay.Case.request(inst)
            after,s2=inst.request()
            assert s1==s2 and before[1]['content'][1:]==after[1]['content'][1:]
            assert (before!=after)==(inst.pending['kind'] in VERSIONS[profile])
            if inst.addition:
                limit=inst.pending['data']['start'] if inst.pending['kind']=='segment' else history(prior)[-1]['start']
                if inst.pending['kind']=='segment':assert inst.previous['end']==limit
                assert all(x['frame']<=limit for x in inst.notes['recent_observations'])
        print(profile,tag(t),'same schema, same frames, causal only')
if __name__=='__main__':check()
