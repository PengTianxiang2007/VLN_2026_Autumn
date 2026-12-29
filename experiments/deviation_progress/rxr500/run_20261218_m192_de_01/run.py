"""Frozen passive replay on the two retrospective panels. No control or label access."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime,timezone
from pathlib import Path
import hashlib,json,sys,time,traceback,os
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs/deviation_progress/rxr500'/HERE.name
BASE=HERE.with_name('run_20261217_memory_04')
sys.path.insert(0,str(BASE))
from cohort_night import cases,sources,simple,summary
from core.evo_recovery.structured_replay import evaluate
from holdout import check,sha,LOCK
def panel():
    d,e=[list(cases(g,0,150)) for g in ('D','E')]
    assert len(d)==len(e)==300
    tasks=[item for i in range(0,300,2) for item in (d[i],d[i+1],e[i],e[i+1])]
    for (g,a,x),(h,b,y) in zip(tasks[::2],tasks[1::2]):
        assert g==h and a[1:]==b[1:] and a[0]=='A' and b[0]=='S'
        assert x['instruction']==y['instruction']
    assert len({(g,k) for g,k,c in tasks})==600
    return tasks
def now():return datetime.now(timezone.utc).isoformat(timespec='seconds')
def run(port,tag,count):
    lock=check('M192')
    assert lock['method']=='M192' and sha(LOCK)==json.loads((BASE.parents[1]/'current_best.json').read_text())['lock_sha256']
    tasks=panel(); rows=summary(tasks)
    frozen=OUT/'tasks.json'
    if not frozen.exists():
        with frozen.open('x') as f:json.dump(rows,f)
    assert json.loads(frozen.read_text())==list(map(list,rows))
    print(now(),tag,len(rows),sum(x[2] for x in rows),sha(frozen),flush=True)
    dest=OUT/'runs';dest.mkdir(exist_ok=True)
    def process(t):
        g,k,c=t
        name=g+'_'+k
        root=dest/name
        try:root.mkdir()
        except FileExistsError:return
        (root/'owner').write_text(tag)
        print(now(),'begin',name,flush=True)
        for attempt in [1,2]:
            try:
                sub=root/str(attempt)
                start=time.monotonic()
                r=evaluate((c['instruction'],c['actions'],ROOT/c['capture']),sources.expert(k),port,sub,version='M192')
                actual=[(s['start'],s['end'],s['stop']) for s in r['memory']['temporal']]
                assert actual==list(simple.checkpoints(c['actions']))
                (root/'done').write_text(str(attempt))
                print(now(),'done',name,attempt,len(actual),round(time.monotonic()-start,2),flush=True)
                return
            except Exception:
                (root/f'error{attempt}.txt').write_text(traceback.format_exc())
                print(now(),'technical error',name,attempt,flush=True)
                if attempt==2:raise
    failed=[]
    with ThreadPoolExecutor(max_workers=count) as pool:
        for f in as_completed([pool.submit(process,t) for t in tasks]):
            if f.exception():failed.append(str(f.exception())[:150])
    print(now(),'ended',tag,failed,flush=True)
    if failed:sys.exit(1)
if __name__=='__main__':run(int(sys.argv[1]),sys.argv[2],int(sys.argv[3]))

