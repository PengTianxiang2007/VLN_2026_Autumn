"""Frozen, label-free replay. Only identical archived questions may be reused."""
import sys,json,os,time,traceback
from concurrent.futures import ThreadPoolExecutor,as_completed
from cohort_night import ROOT,HERE,OUT,panel,summary,sources,simple,structured
from core.evo_recovery import structured_replay,arrival,simple_replay
from probe import WHOLE
from trail import TRACK
import first,cadence

def get_cached(g,k,c,log,fallback=None):
    path=sources.DATA[g]/'binary'/(k+'.jsonl')
    events={(x['job'],x['end']):x for x in sources.events(path) if 'error' not in x} if path.is_file() else {}
    def ask(instruction,ids,prompt,context):
        assert WHOLE==simple.WHOLE and TRACK==simple.TRACK and instruction==c['instruction']
        key={WHOLE:'global',TRACK:'track'}[prompt],ids[-1]
        if key not in events and fallback:
            return fallback(instruction,ids,prompt,context)
        x=events[key]
        assert x['ids']==ids and x['context']==context
        margin=round(x['lp'].get('No',x['floor'])-x['lp'].get('Yes',x['floor']),5)
        print(json.dumps(dict(cached=key[0],ids=ids,context=context,margin=margin,
                              usage=x['usage'],seconds=x['seconds'])),file=log,flush=True)
        return margin
    return ask

def detect(version,phase,port,g,k,c,log,memory):
    if (phase in ('dev','screen','larger') and version in
        ('M125','M126','M127','M140','M141','M152','M158','M159','M173','M174','M177','M181','M182','M184','M185','M188','M190')
        or (version in ('M130','M131') and phase=='confirm')):
        from segment_read import run
        return run(version,phase,port,g,k,c,log,memory)
    if version in ('M103','M104','M105','M107','M108','M164','M165'):
        from chronological import run
        return run(version,phase,port,g,k,c,log,memory)
    if phase in ('confirm','heldF'):
        from fresh_replay import fresh
        return fresh(version,phase,port,g,k,c,log,memory)
    if version in ('M45','M46','M47','M48'):
        from target import review
        return review(version,phase,port,g,k,c,log,memory)
    if version in ("M21","M22","M23","M26","M27","M28","M32","M35","M37"):
        from reuse import compare
        return compare(version,phase,port,g,k,c,log,memory)
    folder=ROOT/c['capture']
    actions=c['actions']
    if version=='M13-simple':
        # Fill only missing binary answers. Do this separately from JSON batches.
        ask=get_cached(g,k,c,log,fallback=simple_replay.qwen(port,folder,log))
        m=dict(instruction=c['instruction'],timeline=memory['temporal'])
        return simple.monitor(m,actions,ask)
    stop=get_cached(g,k,c,log)
    ordinary=structured_replay.qwen(port,folder,log)
    if '-' in version and version.split('-')[0] in ('M16','M29','M38','M39'):
        from consult import run
        parent,mode=version.split('-',1)
        return run(parent,mode,phase,port,g,k,c,log,memory,folder,stop)
    if version=='M42':
        import in_transit,forecast
        mid=in_transit.session(port,folder,log)
        def read(ids,data):
            return (ordinary if data['proposed_stop'] else mid)(ids,data)
        return forecast.monitor(memory,actions,read,stop)
    if version=='M38':
        import spatial_first,forecast
        return forecast.monitor(memory,actions,spatial_first.session(port,folder,log),stop)
    if version=='M50':
        import spatial_first
        return spatial_first.compare(phase,port,g,k,c,log,memory,folder)
    if version=='M36':
        import choice,forecast
        return forecast.monitor(memory,actions,choice.session(port,folder,log),stop)
    if version in ('M29','M30'):
        import forecast
        runner=forecast.session(version,port,folder,log)
        if version=='M29' and phase in ('dev','screen','larger'):
            from reuse import previous,replay_ask
            cached=replay_ask(previous('M16',phase,g,k)[:1],log)
            def read(ids,data):return (cached if 'words' in data else runner)(ids,data)
        else:
            read=runner
        return forecast.monitor(memory,actions,read,stop)
    if version in ('M24','M25'):
        import movement
        return movement.monitor(memory,actions,movement.session(port,folder,log),stop,ordinary,global_views=version=='M25')
    if version=='M31':
        return cadence.monitor(memory,actions,ordinary,stop)
    if version=='M49':
        return cadence.compare(phase,port,g,k,c,log,memory,folder)
    if version=='M16':
        return arrival.monitor(memory,actions,ordinary,stop,version)
    if version=='M20':
        check=first.session(port,folder,log)
        def ask(ids,data):
            return (ordinary if data['proposed_stop'] else check)(ids,data)
        return first.monitor(memory,actions,ask,stop)
    raise ValueError(version)

def main(tag,service='server'):
    version,phase=tag.rsplit('_',1)
    assert service=='server' or (service=='pilot' and phase in ('dev','screen','larger'))
    if phase.startswith('held'):
        from holdout import check,service_record
        assert check(version)['serving']==service_record()
    start=time.monotonic()
    port=json.loads((OUT/(service+'.json')).read_text())['port']
    dest=OUT/tag
    dest.mkdir(exist_ok=True)
    tasks=panel(phase)
    manifest=summary(tasks)
    assert [list(r) for r in manifest]==json.loads((HERE/(phase+'_tasks.json')).read_text())
    def evaluate(job):
        g,k,c=job
        path=dest/(g+'_'+k)
        done=path/'result.json'
        if done.is_file():return
        if path.exists():path.rename(dest/(path.name+'.partial-'+str(time.time_ns())))
        path.mkdir()
        t=time.monotonic()
        m=structured.new_memory(c['instruction'])
        m['capture']=c['capture']
        try:
            with (path/'requests.jsonl').open('x') as log:
                rows=list(detect(version,phase,port,g,k,c,log,m))
        except ValueError as exc:
            if hasattr(exc,'partial_response'):
                (path/'incomplete_response.txt').write_text(str(exc.partial_response))
            raise
        n=len(rows)
        assert n==len(list(cadence.schedule(version,c['actions'])))==len((path/'requests.jsonl').read_text().splitlines())
        result=dict(memory=m,seconds=time.monotonic()-t,version=version,expert=sources.expert(k))
        tmp=path/'pending'
        tmp.write_text(json.dumps(result,ensure_ascii=False))
        tmp.replace(done)
        print(time.strftime('%T'),tag,g,k,n,round(result['seconds'],1),flush=True)
    tasks.sort(key=lambda x:len(list(simple.checkpoints(x[2]['actions']))),reverse=True)
    errors=0
    print('begin',tag,len(tasks),time.strftime('%T'),flush=True)
    workers=7 if service=='pilot' else int(os.environ.get('N_CONCURRENT','14'))
    with ThreadPoolExecutor(workers) as pool:
        futures={pool.submit(evaluate,x):x[:2] for x in tasks}
        for f in as_completed(futures):
            try:f.result()
            except Exception:
                print('failed',futures[f],flush=True)
                traceback.print_exc()
                errors+=1
    print('finished',tag,round(time.monotonic()-start,2),'errors',errors,flush=True)
    if errors:raise RuntimeError(f'{errors} tasks need attention')
if __name__=='__main__':
    import fcntl
    with (OUT/'job.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        main(sys.argv[1])
