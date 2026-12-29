"""Isolated predeclared v106 observations. No labels, activities after STOP, or candidate rules."""
import concurrent.futures as futures
import json,sys,threading,time,urllib.request,os,hashlib
from native_pair import configure,capture,recordings
from reserve import ref,read,now,once,HERE,OUT,PRIOR,PLAN,ROOT,sha
from judges import record
# The legacy transfer package has its own top-level module named reserve.
# Both local wrappers have already bound their own imports.
cohort=sys.modules.pop('reserve')
sys.path.insert(0,str(ref.OPEN/'run_20261216_evo_transfer_01'))
from inputs import base
from final_replay import task
from evaluate_profiles import verify
from integrity import affected

LOCK=HERE/'observations.json'


def protocol():
    verify()
    old=read(ref.GUARD/'locked.json')
    for p,h in old['sources'].items():assert sha(ROOT/p)==h
    return dict(plan=sha(PLAN),parent=sha(PRIOR/'frozen.json'),features=['repeat'],
                settings=old['settings'][:1],template=read(ref.OUT/'slot-1.json')['template'],
                sources={p:sha(HERE/p) for p in ['base_pass.py','judges.py','native_pair.py','reserve.py']},
                paired='All 150 English Guide pairs in the predetermined order. Export front RGB only. '
                       'Run the unmodified shared v106 JSON reader. Do not use the outputs for policy selection.')


def jobs(plan,folder):
    n=0
    for ref in plan['paired']:
        key=ref['episode_id']
        experts=[('asena','A'),('streamvln','S')]
        for expert,_ in experts:
            while not capture.paths(expert,'d',key).exists():
                if (OUT/'native'/expert/'complete.json').exists():raise RuntimeError('Incomplete recording')
                time.sleep(5)
        # 'scored' is a technical feasibility flag. Success and SPL are written
        # by the native exporter only to isolated scoring files.
        if not all(read(capture.paths(e,'d',key))['scored'] for e,_ in experts):continue
        n+=1
        for expert,prefix in experts:
            k=f'{prefix}{n:03d}'
            c=recordings.export(ref,expert,'d',k)
            assert set(c)=={'key','instruction','actions','capture'}
            if not (folder/(k+'.json')).exists():yield c
        if n==plan['target']:break
    assert n==plan['target']
    recordings.test()


def endpoint(slot):
    client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    path=record(slot)
    if not path.is_file():return
    host='http://127.0.0.1:'+read(path)['port']
    try:
        if client.open(host+'/health',timeout=3).status==200:return host+'/v1/chat/completions'
    except OSError:return


def run(slots):
    config=protocol()
    assert config==read(LOCK)
    folder=OUT/'json_pass'
    folder.mkdir(parents=True,exist_ok=True)
    plan=configure()
    stream=iter(jobs(plan,folder))
    mutex=threading.Lock()
    finished=threading.Event()
    def worker(slot):
        while not finished.is_set():
            url=endpoint(slot)
            if not url:
                finished.wait(10)
                continue
            with mutex:
                if finished.is_set():return
                try:
                    c=next(stream,None)
                except Exception:
                    finished.set()
                    raise
                if c is None:
                    finished.set()
                    return
            try:
                task(c,slot,url,base.image,folder,config)
                print(now(),'done',c['key'],slot,flush=True)
            except Exception as ex:
                print(now(),'incomplete',c['key'],slot,type(ex).__name__,str(ex)[:100],flush=True)
    assert set(slots)<=set('12346') and len(slots)==len(set(slots))
    print(now(),'start',slots,flush=True)
    with futures.ThreadPoolExecutor(max_workers=3*len(slots)) as pool:
        fs=[pool.submit(worker,s) for i in range(3) for s in slots]
        for f in futures.as_completed(fs):f.result()
    seal=read(HERE/'paired_sealed.json')
    assert all((folder/(k+'.json')).is_file() for k in seal['front'])
    assert not affected(folder)
    print(now(),'complete',len(seal['front']),flush=True)


if __name__=='__main__':
    if sys.argv[1]=='lock':
        candidate=protocol()
        if not LOCK.exists():once(LOCK,candidate)
        assert candidate==read(LOCK)
        print(sha(LOCK))
    else:run(sys.argv[1])
