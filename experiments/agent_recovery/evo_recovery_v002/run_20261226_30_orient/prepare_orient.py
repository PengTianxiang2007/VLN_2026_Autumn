"""Split the actually observed cold action stream before its first translation."""
from collections import Counter
from pathlib import Path
import math
import sys
from statistics import mean,median

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
PAST=BASE/'run_20261226_10b_interaction'
sys.path[:0]=[str(ROOT),str(PAST),str(BASE)]
from run import ORACLE,BASE as R2,OUT as SOURCE,SELECT,read,ARMS,spin,save,digest
from core.evo_turnback.orient import leading,gap
from paired import table,dump


def folder(d,e):return d/'episodes'/('episode-'+e)


def compute():
    f=ORACLE/'matched.json'
    assert digest(f)==SELECT
    tasks=read(f)
    assert len(tasks)==60
    rows=[]
    for r in tasks:
        e=r['eid']
        loc=folder(SOURCE,e)
        assert (loc/'scored.json').exists()
        q=read(loc/'off_original.json')
        t=r['t']
        assert q['h']==t==len(q['prelude']) and q['prelude']==r['actions'][:t]
        decision=leading(('SFLR'[i] for i in q['actions']),500-t)
        ref=''.join('SFLR'[a] for a in spin(r))
        assert len(decision)<=min(12,499-t)
        source='off' if not decision else 'heading' if decision==ref else 'new'
        i=len(decision)
        state='limit' if i==min(12,499-t) else 'SFLR'[q['actions'][i]]
        assert state in ('limit','F','S')
        original=gap('',ref)
        final=gap(decision,ref)
        p=dict(eid=e,scene=r['scene'],t=t,moving=int(r['goal_dist']>=3),turn=decision,
               ending=state,reuse=source,start=original,end=final,reference=ref,
               before=q['prelude'],instruction=r['original'],slots=q['slots'],hashes=q['prefix_hashes'],
               initial=q['point'],xyz=q['xyz'][:t+i+1])
        rows.append(p)
    dst=OUT/'cases.json'
    if dst.is_file():assert read(dst)==rows
    else:save(dst,rows)
    print('manifest',digest(dst))
    table(HERE/'directions.csv',[{k:r[k] for k in ('eid','scene','t','moving','turn','ending','reuse','start','end','reference')} for r in rows])
    result={}
    for g,rr in [('all',rows),('moving',[r for r in rows if r['moving']])]:
        v=dict(n=len(rr),choices=Counter(q['reuse'] for q in rr),ended=Counter(q['ending'] for q in rr),
          mean_steps=mean(len(r['turn']) for r in rr),mean_before=mean(r['start'] for r in rr),
          mean_after=mean(r['end'] for r in rr),median_before=median(r['start'] for r in rr),
          median_after=median(r['end'] for r in rr),near_before=sum(r['start']<=45 for r in rr),
          near_after=sum(r['end']<=45 for r in rr),better=sum(r['end']<r['start'] for r in rr),
          worse=sum(r['end']>r['start'] for r in rr))
        result[g]=v
        print(g,v)
    dump(HERE/'orientation.json',result)


if __name__=='__main__':compute()
