"""Continue only after scoring Q4-10. Run two ablations, then fixed15 offline and live."""
from pathlib import Path
import fcntl,json,sys,os,time,signal,subprocess,traceback
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
LIVE=HERE.with_name('run_20261227_qwen4_q4live40_01')
PRIOR=OUT.with_name(LIVE.name)
VENV=ROOT.parents[2]/'envs/qwen4-gguf/bin/python'
EXPERTS=['asena','streamvln']
def load(p):return json.loads(p.read_bytes())
def utc():return time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
LAST='--last' in sys.argv
STATE=OUT/'last' if LAST else OUT
def post(phase,**extra):
    p=STATE/'status.tmp'
    p.write_text(json.dumps(dict(phase=phase,pid=os.getpid(),utc=utc(),**extra))+'\n')
    p.replace(STATE/'status.json')
    if getattr(post,'last',None)!=phase:
        print(utc(),phase,extra,flush=True)
        post.last=phase
def check_pause():
    if (OUT/'pause').exists() or (STATE/'pause').exists():raise SystemExit('paused')
def live_counts(d,arm):
    return {e:sum(1 for _ in (d/e/'gguf'/arm).glob('*/final.json')) for e in EXPERTS}
def score_live(period):
    env=dict(os.environ,Q4_LIVE_PERIOD=str(period))
    subprocess.run([sys.executable,'-IBS',str(LIVE/'score.py'),'--final'],env=env,cwd=ROOT,check=True)
    scores=LIVE if period==10 else HERE/('online5' if period==5 else 'online')
    assert load(scores/'summary.json')['all']['n']==40
    assert (scores/'timings.csv').is_file()
def wait_for_live():
    while True:
        check_pause()
        states=[load(PRIOR/e/'status.json') for e in EXPERTS]
        done=live_counts(PRIOR,'fixed10')
        if all(s['phase']=='complete' for s in states):
            assert list(done.values())==[20,20]
            break
        if any(s['phase']=='interrupted' for s in states):raise RuntimeError('Q4 10-step evaluation interrupted')
        post('waiting_for_live10',completed=done)
        time.sleep(8)
    post('scoring_live10',completed=done)
    score_live(10)

def run_stage(phase):
    check_pause()
    folder=OUT/phase
    video=phase in ('online','online5')
    period=5 if phase in ('offline5','online5') else 15
    arm=f'fixed{period}'
    if video:
        assert load(OUT/('offline5' if period==5 else 'offline')/'status.json')['phase']=='complete'
        commands={e:['bash',str(LIVE/'start.sh'),e] for e in EXPERTS}
        env=dict(os.environ,Q4_LIVE_PERIOD=str(period))
    else:
        expected={'no_progress':500,'no_spatiotemporal':500} if phase=='ablation' else {arm:500}
        if (folder/'status.json').exists() and load(folder/'status.json')['phase']=='complete':
            assert load(folder/'status.json')['completed']==expected and (HERE/phase/'paired.csv').exists()
            return
        commands={phase:[str(VENV),'-Bu',str(HERE/'offline.py'),phase]}
        env=os.environ.copy()
    running={}
    post(phase,completed={})
    try:
        for k,cmd in commands.items():
            with (folder/'dispatch.log').open('ab') as log:
                running[k]=subprocess.Popen(cmd,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,cwd=ROOT)
        while running:
            check_pause()
            for k,p in list(running.items()):
                if p.poll() is None:continue
                if p.returncode:raise RuntimeError(f'{phase} {k} exited {p.returncode}')
                del running[k]
            if video:done=live_counts(folder,arm)
            else:done=load(folder/'status.json').get('completed',{}) if (folder/'status.json').exists() else {}
            post(phase,completed=done,children={k:p.pid for k,p in running.items()})
            if running:time.sleep(8)
    finally:
        for p in running.values():
            if p.poll() is None:p.terminate()
        for p in running.values():p.wait(timeout=120)
    if video:
        assert all(load(folder/e/'status.json')['phase']=='complete' for e in EXPERTS)
        assert list(done.values())==[20,20]
        post(f'scoring_live{period}',completed=done)
        score_live(period)
        subprocess.run([sys.executable,'-IBS',str(HERE/('all_periods.py' if period==5 else 'compare_live.py'))],cwd=ROOT,check=True)
    else:
        assert load(folder/'status.json')['phase']=='complete' and done==expected
        assert (HERE/phase/'paired.csv').is_file() and (HERE/phase/'summary.json').is_file()

def main():
    if LAST:
        while True:
            check_pause()
            current=load(OUT/'status.json')
            if current['phase']=='complete':break
            post('waiting_for_15',previous=current['phase'],previous_completed=current.get('completed'))
            time.sleep(12)
        assert current['completed']==dict(no_progress=500,no_spatiotemporal=500,fixed15=500,online15=40)
        assert (HERE/'paired_timing.csv').is_file() and (HERE/'online/timings.csv').is_file()
        for stage in ['offline5','online5']:run_stage(stage)
        post('complete',completed=dict(fixed5=500,online5=40))
        return
    wait_for_live()
    for stage in ['ablation','offline','online']:run_stage(stage)
    post('complete',completed=dict(no_progress=500,no_spatiotemporal=500,fixed15=500,online15=40))
if __name__=='__main__':
    lock=(STATE/'pipeline.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    def stop(sig,frame):raise SystemExit(128+sig)
    signal.signal(signal.SIGTERM,stop)
    try:main()
    except BaseException:
        post('interrupted',error=traceback.format_exc())
        raise
