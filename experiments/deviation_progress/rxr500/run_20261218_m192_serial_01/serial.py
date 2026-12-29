import sys,json,csv,time,hashlib,statistics,shutil
from datetime import datetime,timezone
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.with_name('run_20261217_memory_04')))
from cohort_night import ROOT,cases,sources,simple
from holdout import check
from core.evo_recovery import structured_replay as api,route_review_interval as interval,structured
OUT=ROOT/'outputs/deviation_progress/rxr500'/HERE.name
check('M192')
tasks=[]
for g,order in [('D','ASAS'),('E','ASA'),('F','SAS')]:
    pairs=list(cases(g,0,150))
    keys=sorted({k[1:]for _,k,_ in pairs},key=lambda i:hashlib.sha256(('M192-serial-20261218-'+g+i).encode()).digest())
    tasks.extend(next(t for t in pairs if t[1]==a+i) for a,i in zip(order,keys))
assert len(set(c['instruction'] for g,k,c in tasks))==10
meta=[(g,k,Path(c['capture']).parts[-2 if k.startswith('A')else -3],len(list(simple.checkpoints(c['actions']))))for g,k,c in tasks]
print(meta,flush=True)
(HERE/'sample.json').write_text(json.dumps(meta))
if '--list' in sys.argv:sys.exit()
while not (OUT/'model/port').exists():time.sleep(2)
port=int((OUT/'model/port').read_text())
api.prediction(None,ROOT,interval.SEGMENT,schema=interval.followup_schema(4),fixed_spacing=True)
_,_,warm=next(t for t in cases('D',0,150) if t[2]['instruction'] not in {c['instruction'] for _,_,c in tasks})
a=warm['actions'];s,e,st=next(simple.checkpoints(a))
ids,data=structured.review_input(structured.new_memory(warm['instruction']),a[:e],s,e,st)
api.prediction(port,ROOT/warm['capture'],structured.SYSTEM,schema=structured.SCHEMA)(ids,data)
print('Warm ready',time.strftime('%T'),flush=True)
rows=[]
with (HERE/'M192_RxR_serial10.csv').open('x') as f:
    for i,((g,k,c),(_,_,ep,n)) in enumerate(zip(tasks,meta),1):
        out=OUT/(g+'_'+k)
        sample=c['instruction'],c['actions'],ROOT/c['capture']
        start=datetime.now(timezone.utc).isoformat(timespec='milliseconds')
        print('begin',i,g,k,start,flush=True)
        t=time.perf_counter()
        r=api.evaluate(sample,sources.expert(k),port,out,version='M192')
        wall=time.perf_counter()-t
        end=datetime.now(timezone.utc).isoformat(timespec='milliseconds')
        logs=list(map(json.loads,(out/'requests.jsonl').read_text().splitlines()))
        calls=[p for x in logs for p in x.get('parts',[x])]
        assert len(logs)==n and all('cached' not in p for p in calls)
        assert [(x['start'],x['end'],x['stop'])for x in r['memory']['temporal']]==list(simple.checkpoints(sample[1]))
        row=dict(order=i,group=g,key=k,episode=ep,expert=sources.expert(k),steps=len(sample[1])-int(sample[1][-1]==0),checks=n,calls=len(calls),wall_s=round(wall,4),http_s=round(sum(p['seconds'] for p in calls),4),start_utc=start,end_utc=end)
        if not rows:
            w=csv.DictWriter(f,fieldnames=list(row));w.writeheader()
        w.writerow(row);f.flush();rows.append(row)
        print('done',i,len(calls),round(wall,3),flush=True)
assert all(a['end_utc']<=b['start_utc']for a,b in zip(rows,rows[1:]))
for expert in ('all','asena','streamvln'):
    xs=[x for x in rows if expert in ('all',x['expert'])]
    ts=[x['wall_s']for x in xs]
    print(expert,len(ts),sum(ts),statistics.mean(ts),statistics.median(ts),min(ts),max(ts),sum(x['calls']for x in xs))
shutil.copy(HERE/'M192_RxR_serial10.csv','/mnt/data/')
