"""Inspect OpenNav only. Diagnose the historical policy gap, never a runtime input."""
from collections import Counter
from report import score,save,read
from cohort_night import panel,OUT,HERE
from interval_replay import stage_log
from reuse import previous
import json,sys

def failures(model,phases):
    hist={row['key']:row for row in read(HERE/'legacy_gap_open.csv')}
    results=[]
    for phase in phases:
        assert phase in ('dev','screen','larger','confirm')
        for row in score(phase,model):
            k=row['key']
            base=json.loads((OUT/(model+'_'+phase)/('open_'+k)/'result.json').read_text())['memory']
            t=base['temporal']
            whole=previous('M39','confirm','open',k)[-1]
            local=previous('M119','confirm','open',k)[-1]
            c=base['progress']
            if t[-1]['stop']:
                assert len(t)>1
                w=whole['answer']
                l=local['answer']['assessment']
                st=stage_log(k)['answer']
                off=t[-2]['verdict']=='off'
                cause='pending' if off else st
                alarm=w=='No' if off else (st in 'CD' or (st=='A' and l in ('substantial','incompatible')))
            else:w=l=st=cause='na';alarm=False
            hit=row['early'] or alarm
            pre=t[:-1] if t[-1]['stop'] else t
            idx=next((i for i,x in enumerate(pre) if x['alarm']),0)
            repeat=idx and pre[idx-1]['fact']==pre[idx]['fact']
            results.append(dict(key=k,success=row['success'],hist=hist[k]['old'],alarm=int(hit),early=row['early'],
                end=int(alarm),cause=cause,stage=st,whole=w,local=l,goals=len(c['goals']),proof=len(c['proof']),
                last=pre[-1]['verdict'],text=pre[-1]['fact'],repeat=int(repeat)))
    save(HERE/('open_diagnostic_'+model+'_'+phases[0]+'.csv'),results)
    for s in (0,1):
        group=[r for r in results if r['success']==s]
        print('success',s,'N',len(group),'H/A',sum(r['alarm'] for r in group),'first at end',Counter(r['cause'] for r in group if not r['early'] and r['alarm']))
        print('early',len([r for r in group if r['early']]),'repeat',sum(r['repeat'] for r in group),
            'no alarm',Counter(r['cause'] for r in group if not r['alarm']))
        if not s:
            missed=[r for r in group if not r['alarm'] and int(r['hist'])]
            for r in missed:
                print(r['key'],r['cause'],r['whole'],r['local'],str(r['proof'])+'/'+str(r['goals']),r['text'])
if __name__=='__main__':failures(sys.argv[1],sys.argv[2:])
