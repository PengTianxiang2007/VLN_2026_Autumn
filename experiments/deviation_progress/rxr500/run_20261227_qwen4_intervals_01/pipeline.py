"""Pure CPU dependency watcher. Reserve no GPU until all three comparisons finish."""
import csv
import fcntl
import os
import signal
import subprocess
import time
import traceback
from statistics import mean
from context import HERE, LIVE, LIVE_OUT, OUT, ROOT, CLOCKS, load, ready, save, utc

def status(phase,**extra):
    save(OUT/'status.json',dict(phase=phase,utc=utc(),pid=os.getpid(),**extra))

def check_pause():
    if (OUT/'pause').exists():
        raise SystemExit('paused')

def stage(name,target):
    path=OUT/name/'status.json'
    def done():
        if not path.exists():return False
        s=load(path)
        return s['phase']=='complete' and s['completed']==target
    if done():return
    for attempt in range(2):
        check_pause()
        assert ready()
        print(utc(),'starting',name,attempt,flush=True)
        child=subprocess.Popen(['bash',str(HERE/'start.sh'),name],cwd=ROOT,start_new_session=True)
        try:
            while child.poll() is None:
                check_pause()
                s=load(path) if path.exists() else {}
                status(name,dispatcher=child.pid,attempt=attempt,progress=s.get('completed',{}),
                       state=s.get('phase','starting'))
                time.sleep(15)
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=180)
        if child.returncode==0 and done():return
        if (OUT/name/'pause').exists():raise SystemExit('paused')
        time.sleep(30)
    raise RuntimeError(name+' did not complete, inspect its logs')

def compare_timing():
    data={}
    for directory in (LIVE/'fp8', HERE/'online'):
        with (directory/'timings.csv').open() as f:
            rows=list(csv.DictReader(f))
        assert len(rows)==120
        for r in rows:
            assert int(r['seed'])==100 and r['model']=='Qwen4-35B-A3B-FP8' and int(r['takeovers'])==0
            key=(r['group'],r['expert'],r['episode'],r['seed'])
            by_clock=data.setdefault(key,{})
            assert r['arm'] not in by_clock
            by_clock[r['arm']]=r
    clocks=['adaptive','fixed10',*CLOCKS]
    assert len(data)==60 and all(set(pair)==set(clocks) for pair in data.values())
    report=['# 同一 FP8 监督模型的间隔与在线时间','',utc(),'',
            '每种监督对两位专家各测 30 局。同一 episode、专家和 seed 配对，包含失败。时间按秒统计，平均总耗时包含末次监督。两批任务不在同一时段，运行负载可能不同。','',
            '|专家|激活|原始 SR|原始 SPL|监督 SR|监督 SPL|平均总耗时|专家等待|等待占比|收尾|每局调用|与 10 步动作相同|平均耗时差（相对 10 步）|',
            '|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    detail=[]
    for key,pair in data.items():
        ref=pair['fixed10']
        for arm in clocks:
            row=pair[arm]
            assert all(row[k]==ref[k] for k in ('tag','baseline_success','baseline_spl'))
            detail.append(dict(row,same_actions_as_10=int(row['actions']==ref['actions']),
                               minus_10_s=float(row['wall_s'])-float(ref['wall_s'])))
    for expert in ['all','asena','streamvln']:
        for clock in clocks:
            rows=[r for r in detail if r['arm']==clock and expert in ('all',r['expert'])]
            def avg(k):return mean(float(r[k]) for r in rows)
            def sr(k):return f"{sum(int(float(r[k])) for r in rows)}/{len(rows)} ({avg(k):.1%})"
            cells=[expert,clock,sr('baseline_success'),f"{avg('baseline_spl'):.4f}",sr('success'),
                f"{avg('spl'):.4f}",f"{avg('wall_s'):.2f}",f"{avg('expert_wait_s'):.2f}",
                f"{avg('expert_wait_s')/avg('expert_s'):.1%}",f"{avg('after_expert_s'):.2f}",
                f"{avg('calls'):.2f}",str(sum(r['same_actions_as_10'] for r in rows)),f"{avg('minus_10_s'):+.2f}"]
            report.append('| '+' | '.join(cells)+' |')
    with (HERE/'timing_comparison.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(detail[0]))
        w.writeheader()
        w.writerows(detail)
    (HERE/'timing_comparison.md').write_text('\n'.join(report)+'\n')

def main():
    while not ready():
        check_pause()
        info=load(LIVE_OUT/'status.json')
        status('waiting_for_previous',watching=LIVE.name,previous_phase=info['phase'],
               previous_completed=info.get('completed',{}))
        time.sleep(20)
    print(utc(),'all preceding jobs finished',flush=True)
    stage('offline',{k:500 for k in CLOCKS})
    stage('online',{'fp8':{k:60 for k in CLOCKS}})
    compare_timing()
    status('complete',offline={k:500 for k in CLOCKS},online={k:60 for k in CLOCKS})

if __name__=='__main__':
    guard=(OUT/'pipeline.lock').open('a')
    fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
    def end(sig,frame):raise SystemExit(128+sig)
    signal.signal(signal.SIGTERM,end)
    try:main()
    except BaseException:
        status('interrupted',error=traceback.format_exc())
        raise
