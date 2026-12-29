"""Replay exactly the experimental answers through the public detector, without a new model call."""
import json
from unittest.mock import patch
from cohort_night import panel,OUT,simple,structured
from core.evo_recovery import arrival,structured_replay,route_review
from forecast import CONTINUE,FIELDS
from collections import Counter

def verify():
    cnt=Counter()
    assert route_review.FOLLOWUP_SYSTEM==CONTINUE
    for phase in ('dev','screen','larger'):
        for g,k,c in panel(phase):
            path=OUT/('M39_'+phase)/(g+'_'+k)
            logs=[json.loads(l) for l in (path/'requests.jsonl').read_text().splitlines()]
            history=json.loads((path/'result.json').read_text())['memory']
            idx=iter(logs)
            m=structured.new_memory(c['instruction'])
            m['capture']=c['capture']
            def reader(port,f,log,system=structured.SYSTEM,schema=structured.SCHEMA):
                def ask(ids,data):
                    x=next(idx)
                    assert x['frames']==ids and x['data']==data
                    initial='words' in data
                    assert system==(structured.SYSTEM if initial else CONTINUE)
                    assert schema==structured.obj(**{k:v for k,v in FIELDS.items() if initial or k!='cuts'})
                    cnt['joint']+=1
                    return x['answer']
                return ask
            def terminal(text,ids,question,context):
                x=next(idx)
                assert (text,ids,question,context)==(c['instruction'],x['ids'],simple.WHOLE,x['context'])
                cnt['stop']+=1
                return x['margin']
            with patch.object(structured_replay,'qwen',reader):
                ask=structured_replay.reader('M39',0,None,None)
                stream=arrival.monitor(m,c['actions'],ask,terminal,'M39')
                rows=list(stream)
            assert len(rows)==len(logs) and m==history, k
            cnt['records']+=1
            cnt.update('error_'+e for r in rows for e in r['errors'])
            cnt['has_fork']+=bool(m['spatial'])
            cnt['has_choice']+=any(f['choice'] for f in m['spatial'])
            cnt['first_at_stop']+=int(not any(t['alarm'] for t in rows if not t['stop']) and rows[-1]['stop'] and rows[-1]['alarm'])
    print(cnt)
if __name__=='__main__':verify()
