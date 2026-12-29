"""Exercise the same incremental decision on raw, matched OpenNav responses."""
import io
import json
import sys
from collections import Counter
from report import OUT, panel
from cohort_night import simple,structured
from pilot_results import load,previous
from stage_confirmation import apply
import staged


def run(service):
    assert service in ('confirm','pilot')
    checks=Counter()
    for phase in ('dev','screen','larger'):
        for g,k,c in panel(phase):
            assert g=='open'
            a=c['actions']
            history=previous('M39','confirm',k)
            memory=structured.new_memory(c['instruction'])
            log=io.StringIO()
            def first(ids,data):
                return load(OUT/(service+'-stage_'+phase)/(k+'.json'))
            def second(ids,data):
                return (previous('M119','confirm',k)[-1] if service=='confirm' else
                        load(OUT/('pilot-radius_'+phase)/(k+'.json')))
            ask=staged.judge(log,first,second)
            for i,(s,e,stop) in enumerate(simple.checkpoints(a)):
                if not stop:
                    ids,data=structured.review_input(memory,a[:e],s,e,False)
                    old=history[i]
                    assert old['frames']==ids and old['data']==data
                    structured.update(memory,ids,data,old['answer'],a[:e])
                    continue
                p=memory['progress']
                proof=list(p['proof'])
                forks=list(memory['spatial'])
                row=staged.terminal(memory,a,s,e,ask)
                r=p['arrival']
                payload=json.loads(log.getvalue())
                assert row['views']==payload['frames']==r['views']
                assert p['proof']==proof and memory['spatial']==forks
                assert row['executed']==''.join('SFLR'[x] for x in a[s:e])
                expected,extra=apply(r['stage'],r.get('assessment'),'M120')
                assert (row['alarm'],row['requests'])==(expected,1+extra)
                assert len(payload['parts'])==row['requests']
                assert all(x['frames'][-1]==e for x in payload['parts'])
                assert ('approach_views' in row)==bool(extra)
                checks[r['stage']]+=1
            assert ''.join(r['executed'] for r in memory['temporal'])==''.join(
                'SFLR'[x] for x in a[:memory['temporal'][-1]['end']])
    assert sum(checks.values())==197
    print(service,checks,'all stage decisions and requests checked')


if __name__=='__main__':
    run(sys.argv[1])
