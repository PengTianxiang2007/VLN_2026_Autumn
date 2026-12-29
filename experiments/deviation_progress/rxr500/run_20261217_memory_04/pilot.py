"""One isolated Qwen question per proposed STOP. No scores or future frames."""
from cohort_night import OUT,HERE,ROOT,panel,simple,summary
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import io,sys,json,subprocess,fcntl,time,traceback,urllib.request
import terminal_probes

def prefix(k,c,start,ledger=False):
    from core.evo_recovery import structured
    from reuse import previous
    m=structured.new_memory(c['instruction'])
    actions=c['actions'][:start]
    refs=previous('M39','confirm','open',k)
    for (a,b,stop),z in zip(simple.checkpoints(actions),refs):
        assert not stop
        ids,data=structured.review_input(m,actions,a,b,False)
        assert z['data']==data and z['frames']==ids
        structured.update(m,ids,data,z['answer'],actions[:b])
    assert m['temporal'][-1]['end']==start and len(m['temporal'])+1==len(refs)
    # No terminal assertions, endpoint result or labels enter the STOP query.
    if ledger:
        return [dict(frame=r['evidence'],fact=r['fact']) for r in m['temporal'] if r['fact']]
    p=m['progress']
    return dict(goals=p['goals'],proof=p['proof'],last_observation=p['observation'],
                latest_fork=(m['spatial'] or [None])[-1])

def ask_all(name,phase,port,service='pilot'):
    assert service in ('pilot','confirm')
    assert phase in ('dev','screen','larger')
    tasks=panel(phase)
    assert [list(r) for r in summary(tasks)]==json.loads((HERE/(phase+'_tasks.json')).read_text())
    jobs=[]
    for g,k,c in tasks:
        assert g=='open'
        intervals=list(simple.checkpoints(c['actions']))
        a,b,stop=intervals[-1]
        if stop and len(intervals)>1:
            if name.startswith('verify_'):
                # Only cases sent to this optional question by either OpenNav run.
                if not any(json.loads((OUT/(s+'-stage_'+phase)/(k+'.json')).read_text())['answer']=='A'
                           for s in ('pilot','confirm')):
                    continue
            jobs.append((k,c,a,b))
    tag=service+'-'+name+'_'+phase
    dest=OUT/tag;dest.mkdir(exist_ok=True)
    t=time.monotonic()
    print('begin',tag,len(jobs),time.strftime('%T'),flush=True)
    def work(job):
        k,c,a,b=job
        path=dest/(k+'.json')
        if path.exists():return
        t1=time.monotonic()
        log=io.StringIO()
        prior=prefix(k,c,a,name.startswith('notes_')) if name.startswith(('guided_','notes_')) else None
        terminal_probes.ask(name,port,ROOT/c['capture'],log,c['instruction'],c['actions'][:b],a,b,prior)
        result=json.loads(log.getvalue())
        ids=result.get('frames',result.get('ids'))
        assert ids==sorted(set(ids)) and 0<=min(ids) and ids[-1]==b and len(ids)<=8
        tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(result,ensure_ascii=False));tmp.replace(path)
        print(time.strftime('%T'),tag,k,round(time.monotonic()-t1,2),flush=True)
    errors=0
    with ThreadPoolExecutor(7 if service=='pilot' else 14) as pool:
        futures={pool.submit(work,x):x[0] for x in jobs}
        for f in as_completed(futures):
            try:f.result()
            except Exception:
                print('failed',futures[f],flush=True);traceback.print_exc();errors+=1
    print('finished',tag,round(time.monotonic()-t,2),'errors',errors,flush=True)
    if errors:raise RuntimeError(errors)

if __name__=='__main__':
    if sys.argv[1] in ('run','confirm'):
        main=sys.argv[1]=='confirm'
        port=int(json.loads((OUT/('server.json' if main else 'pilot.json')).read_text())['port'])
        client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(240):
            try:
                with client.open(f'http://127.0.0.1:{port}/health',timeout=3):break
            except OSError:time.sleep(2)
        else:raise RuntimeError('pilot unavailable')
        for phase in sys.argv[2].split('+'):
            for name in sys.argv[3:]:
                with (OUT/('job.lock' if main else 'pilot.lock')).open('a') as lock:
                    fcntl.flock(lock,fcntl.LOCK_EX)
                    ask_all(name,phase,port,'confirm' if main else 'pilot')
    else:
        label=sys.argv[1]
        with (OUT/(label+'.log')).open('x') as f:
            args=sys.argv[2:] if sys.argv[2]=='confirm' else ['run',*sys.argv[2:]]
            p=subprocess.Popen([sys.executable,'-Bu','pilot.py',*args],stdout=f,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)
        (OUT/(label+'.pid')).write_text(str(p.pid)); print(label,p.pid)
