"""Execute the frozen M192 monitor in homogeneous request batches and log every call."""
from run import *
import io
from core.evo_recovery import structured,structured_replay,route_review_interval as runtime,route_review_stop
from jsonschema import Draft7Validator
from functools import partial,lru_cache
@lru_cache(None)
def validator(spec):
    return Draft7Validator(json.loads(spec))
PANEL=OUT/'formal'
def put(p,data):
    with p.open('x') as h:json.dump(data,h,ensure_ascii=False)
def get(p):return json.loads(p.read_text())
def sub(t):return PANEL/(t[0]+'_'+t[1])
def job(t,kind,fn):
    where=sub(t)
    where.mkdir(exist_ok=True,parents=True)
    out=where/(kind+'.json')
    if out.exists():return get(out)
    for attempt in range(2):
        try:
            ret=fn()
            put(out,ret)
            return ret
        except Exception:
            log=where/(kind+'.'+str(time.time_ns())+'.err')
            log.write_text(traceback.format_exc())
            print(now(),where.name,kind,attempt,'technical error',flush=True)
            if attempt:raise
def query(t,port,kind,system,ids,data,**config):
    def invoke():
        fn=structured_replay.prediction(port,ROOT/t[2]['capture'],system,**config)
        answer=fn(ids,data)
        if 'schema' in config:validator(json.dumps(config['schema'])).validate(answer['answer'])
        return answer
    rec=job(t,kind,invoke)
    assert rec['frames']==ids and rec['data']==data
    return rec
def initial(t,port):
    c=t[2]
    s,e,stop=next(simple.checkpoints(c['actions']))
    m=structured.new_memory(c['instruction'])
    ids,data=structured.review_input(m,c['actions'][:e],s,e,stop)
    return query(t,port,'initial',structured.SYSTEM,ids,data,schema=structured.SCHEMA)
def runphase(tag,port,n,fn):
    start=time.monotonic()
    cfg=check('M192')
    assert cfg['method']=='M192' and sha(LOCK)==json.loads((BASE.parents[1]/'current_best.json').read_text())['lock_sha256']
    tasks=panel()
    assert get(OUT/'tasks.json')==list(map(list,summary(tasks)))
    print(now(),'start',tag,len(tasks),n,flush=True)
    failed=[]
    with ThreadPoolExecutor(n) as pool:
        futures={pool.submit(fn,t,port):t for t in tasks}
        for i,f in enumerate(as_completed(futures),1):
            t=futures[f]
            if f.exception() is not None:
                failed.append(sub(t).name)
                print(now(),'exception',sub(t).name,str(f.exception())[:120],flush=True)
            if i%10==0:print(now(),tag,i,'exceptions',len(failed),round(time.monotonic()-start,2),flush=True)
    print(now(),'end',tag,len(tasks),round(time.monotonic()-start,2),failed,flush=True)
    if failed:raise SystemExit(1)
if __name__=='__main__':
    runphase('initial',int(sys.argv[1]),int(sys.argv[2]),initial)

