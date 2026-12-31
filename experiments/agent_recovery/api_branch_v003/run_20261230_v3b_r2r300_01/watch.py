"""Local supervision is independent of the terminal and the hourly incident review."""
import csv,fcntl,json,os,signal,subprocess,sys,time,traceback
from pathlib import Path
from prepare import HERE,ROOT,OUT,PREV,OLD,CTL,GROUPS,read,save,utc,prepare
import handoff,routes

def log(*args):print(utc(),*args,flush=True)
def record(phase,**kw):
    save(OUT/'watch.json',dict(utc=utc(),pid=os.getpid(),phase=phase,**kw))
def locked(path):
    with path.open('a') as f:
        try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return True
    return False
def stop(*_):
    (OUT/'stop').touch()

def check_stale(base,state):
    # An active case can take arbitrarily long. Only restart an exact simulator
    # when even its frames, model requests AND tool events have all gone silent.
    now=time.time()
    root=OLD if base==PREV else HERE
    for g in state['groups']:
        summary=root/g/'summary.json'
        if not summary.exists():continue
        for case in read(summary)['in_progress']:
            if now-case['start']<2700:continue
            d=base/g/'episodes'/case['episode']
            if (d/'scored.json').exists():continue
            attempts=sorted(d.glob('attempt-*/start.json'))
            if not attempts:continue
            a=attempts[-1].parent
            if (a/'failure.json').exists():continue
            item=read(a/'start.json')
            if item['start']!=case['start'] or item['pid']!=case['pid']:continue
            files=[a/'events.jsonl',a/'start.json',*a.glob('alarm-*/*.json*')]
            if now-max(f.stat().st_mtime for f in files if f.is_file())<2700:continue
            pid=item['pid']
            if not handoff.live(pid):continue
            cmd=handoff.cmd(pid)
            if item['lane'] not in cmd or item['worker'] not in cmd or g not in cmd:continue
            if base==PREV:
                if '--lane' not in cmd or str(OLD/'handover/pipeline.py') not in cmd:continue
                lanes=[v for v in handoff.members(state,g) if v['tag']==item['worker']]
                if len(lanes)<2 or not any(v['pid']==pid and not v['waiting'] for v in lanes):continue
            elif str(HERE/'service.py') not in cmd or 'client' not in cmd:continue
            if (a/'watch_intervention.json').exists():continue
            save(a/'watch_intervention.json',dict(utc=utc(),pid=pid,reason='no_frame_or_request_progress_45min'))
            log('isolating unresponsive client',g,case['episode'],pid)
            os.kill(pid,signal.SIGTERM)

def rxr():
    tails={}
    last=None
    last_update=0
    while not (OUT/'stop').exists():
        try:
            s=read(PREV/'status.json')
            if handoff.ready(s):
                save(CTL/'rxr_complete.json',dict(utc=utc(),scored=600,groups={g:300 for g in handoff.BEFORE}))
                log('verified 600 paired RxR scores')
                return True
            if (PREV/'halt.json').exists():
                record('paused_by_operator',scored=s['scored']);return False
            if not handoff.live(s['pid']) or s['phase']=='interrupted':
                record('rxr_needs_restart',scored=s['scored'])
                if not locked(PREV/'dispatcher.lock') and not any(handoff.live(p) for z in s['groups'].values() for p in z['active'].values()):
                    if any((PREV/g/'halt.json').exists() for g in handoff.BEFORE):
                        time.sleep(30);continue
                    # The original handover launcher will validate all manifests again.
                    with (CTL/'rxr_restart.log').open('ab') as out:
                        sub=subprocess.Popen([sys.executable,'-Bu',str(OLD/'handover/pipeline.py'),'--root',str(OLD),'--resume-pinned'],
                                             cwd=ROOT,stdin=subprocess.DEVNULL,stdout=out,stderr=out)
                    log('restarting interrupted D/E controller',sub.pid)
                    time.sleep(60)
                else:time.sleep(15)
                continue
            if not (CTL/'guard.json').exists():handoff.install()
            groups={g:handoff.poll(s,g,tails) for g in handoff.BEFORE}
            for g in groups:
                h=PREV/g/'halt.json'
                if h.is_file() and read(h).get('reason') in ('login','quota','model'):
                    h.replace(CTL/(g+'-provider-'+str(time.time_ns())+'.json'))
                    log('provider interruption registered',g)
            c=read(PREV/'concurrency.json')
            if s['scored']!=last:
                last=s['scored'];last_update=time.time()
                log('RxR scored',last,'/ 600',[(g,v['scored']) for g,v in groups.items()])
            record('rxr',scored=last,groups=groups,api=c['active'],rate_signals=c['rate_signals'],
                   quiet_seconds=round(time.time()-last_update),resident_pairs=len(c['residents']))
            check_stale(PREV,s)
        except Exception as e:
            traceback.print_exc();record('rxr_check_retry',error=type(e).__name__)
        time.sleep(10)
    return False

def finished():
    if not (OUT/'status.json').exists():return False
    s=read(OUT/'status.json')
    if s['phase']!='complete' or s['scored']!=600 or s['native_scored']!=600:return False
    for g in GROUPS:
        ids=set((HERE/g/'episodes.txt').read_text().split())
        with (HERE/g/'paired.csv').open() as f:rows=list(csv.DictReader(f))
        if len(rows)!=300 or {(r['episode'],r['seed']) for r in rows}!={(i,'100') for i in ids}:return False
    return True

def retries_exhausted():
    s=read(OUT/'status.json')
    if s['phase']!='interrupted' or s.get('reason')!='attempts_exhausted':return False
    record('interrupted',reason=s['reason'],native=s['native_scored'],scored=s['scored'],groups=s['groups'])
    log('R2R attempt limit reached', {g:v['exhausted'] for g,v in s['groups'].items()})
    return True

def run():
    log('monitor active',os.getpid())
    if not rxr():
        if not (CTL/'returned.json').exists():handoff.release()
        return
    while not (OUT/'stop').exists():
        proc=None
        if finished() or retries_exhausted():break
        if not locked(OUT/'dispatcher.lock'):
            with (OUT/'dispatcher.log').open('ab') as log_file:
                proc=subprocess.Popen([sys.executable,'-Bu',str(HERE/'runner.py')],stdin=subprocess.DEVNULL,
                                      stdout=log_file,stderr=log_file,cwd=ROOT)
            log('launched R2R dispatcher',proc.pid)
            time.sleep(5)
        while (proc and proc.poll() is None) or locked(OUT/'dispatcher.lock'):
            if (OUT/'status.json').is_file():
                s=read(OUT/'status.json')
                record('r2r',controller=s['pid'],native=s['native_scored'],scored=s['scored'],groups=s['groups'])
                check_stale(OUT,s)
            time.sleep(10)
        if finished() or retries_exhausted():break
        record('r2r_restart',exit_code=proc.returncode if proc else None)
        time.sleep(30)
    if finished():
        subprocess.run([sys.executable,'-Bu',str(HERE/'report.py'),str(OUT/'paired_all.csv')],check=True)
        record('complete',native=600,scored=600)
        log('verified 600 native and 600 V3-B scores')
        (OUT/'done').touch()
    elif not (CTL/'returned.json').exists():handoff.release()

def main():
    os.umask(0o077)
    if '--check' in sys.argv:
        handoff.check()
        from runner import allow_prior,occupied
        allowed=allow_prior()
        assert all(p in allowed for u,p in occupied())
        import service
        print('Direct route names',[x[0] for x in routes.credentials()])
        print('R2R pairs per expert',len(prepare()))
        return 0
    signal.signal(signal.SIGINT,stop);signal.signal(signal.SIGTERM,stop)
    with (OUT/'watch.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        prepare()
        if not (OUT/'status.json').exists():
            initial={}
            for g in GROUPS:
                save(HERE/g/'summary.json',dict(utc=utc(),scored=0,total=300,in_progress=[],technical_interruptions=[]))
                initial[g]=dict(phase='waiting_for_rxr',scored=0,native=0,total=300,active={},in_progress=0,interruptions=0)
            save(OUT/'status.json',dict(utc=utc(),phase='waiting_for_rxr',pid=os.getpid(),total=600,scored=0,native_scored=0,groups=initial))
        run()
    return 0

if __name__=='__main__':sys.exit(main())
