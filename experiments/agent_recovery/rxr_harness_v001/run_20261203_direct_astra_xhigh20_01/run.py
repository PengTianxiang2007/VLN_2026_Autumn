"""Run the standalone harness on the exact frozen 20 cases used by direct DeepSeek."""
from collections import deque
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from evaluate import check_gpu
from core.paths import model_environment, model_python, model_root

OUT = ROOT / 'outputs' / HERE.relative_to(ROOT/'experiments')
DEEP = OUT.with_name('run_20261203_direct_deepseek_max20_01')
ENDPOINT = 'https://cf.api.fan/v1/responses'
MODEL, EFFORT, GPU, LIMIT = 'gpt-6.2-astra', 'xhigh', 1, 10

def utc():
    return datetime.now(timezone.utc).isoformat()

def read(p):
    return json.loads(p.read_bytes())

def save(p, obj):
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
    tmp.replace(p)

def metrics(rows):
    rows=list(rows)
    n=len(rows)
    wins=sum(int(x['success']) for x in rows)
    return dict(scored=n,successes=wins,sr=wins/n if n else None,
                mean_spl=sum(x['spl'] for x in rows)/n if n else None)

def submit():
    # Share GPU 1 only with the known, already-authorized 20-case Habitat workers.
    table=subprocess.check_output(['nvidia-smi','-i',str(GPU)],text=True)
    residents={int(pid) for pid in re.findall(r'^\|\s*1\s+\S+\s+\S+\s+(\d+)\s+[CG+]+\s+',table,re.M)}
    active={v['pid'] for v in read(DEEP/'status.json')['active'].values()}
    if residents-active:
        raise RuntimeError(f'Unmatched GPU processes: {sorted(residents-active)}')
    check_gpu(GPU,14500,True)
    cases=read(DEEP/'manifest.json')['cases']
    assert len(cases)==len({v['episode_id'] for v in cases})==20
    OUT.mkdir(parents=True,exist_ok=False)
    hashes={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in
            (Path(__file__).resolve(),ROOT/'scripts/run_rxr_recovery_harness.py',ROOT/'core/recovery_harness.py',
             ROOT/'core/recovery_responses.py')}
    plan=dict(seed=100,model=MODEL,effort=EFFORT,endpoint=ENDPOINT,tools='Tool v2',gpu=GPU,
              max_concurrent=LIMIT,source_manifest=str(DEEP/'manifest.json'),cases=cases,submitted=utc(),
              git=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),source_sha256=hashes)
    save(OUT/'manifest.json',plan);save(HERE/'selection.json',plan)
    with (OUT/'supervisor.log').open('xb') as log:
        p=subprocess.Popen([sys.executable,'-Bu',__file__,'supervise'],cwd=ROOT,stdin=subprocess.DEVNULL,
                           stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    print('Supervisor',p.pid,OUT,flush=True)

def supervise():
    cases=read(OUT/'manifest.json')['cases']
    jobs=deque((r,1) for r in cases)
    running={}; scores={}; skipped={}
    env=model_environment('streamvln')
    for k in ('CUDA_VISIBLE_DEVICES','DEEPSEEK_API_KEY','RECOVERY_API_KEY'):
        env.pop(k,None)
    env.update(CUDA_DEVICE_ORDER='PCI_BUS_ID',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
    def status(phase):
        row=dict(utc=utc(),phase=phase,supervisor=os.getpid(),queued=len(jobs),technical_skips=skipped,
                 active={slot:dict(case=case['case'],pid=p.pid) for slot,(p,case,_,_) in running.items()},
                 current=metrics(scores.values()),original=metrics(r['original'] for r in scores.values()))
        save(OUT/'status.json',row)
        return row
    def stop(sig,_):
        raise SystemExit(128+sig)
    signal.signal(signal.SIGTERM,stop)
    try:
        while jobs or running:
            for slot,(proc,case,attempt,dest) in list(running.items()):
                rc=proc.poll()
                if rc is None:continue
                del running[slot]
                if rc==0 and (dest/'result.json').is_file():
                    r=read(dest/'result.json')
                    assert (r['episode_id'],r['seed'],r['original'])==(case['episode_id'],100,case['original'])
                    scores[case['case']]=r
                    save(dest.parent/'score.json',dict(r,attempt=attempt))
                elif attempt==1:
                    jobs.append((case,2))
                else:
                    skipped[case['case']]=str(dest.relative_to(OUT))
            for slot in range(LIMIT):
                if not jobs:break
                if slot in running:continue
                case,attempt=jobs.popleft()
                parent=OUT/'full'/case['case'];parent.mkdir(parents=True,exist_ok=True)
                dest=parent/f'attempt_{attempt:02d}'
                with (parent/f'worker_{attempt:02d}.log').open('xb') as log:
                    proc=subprocess.Popen([str(model_python('streamvln')),'-Bu',__file__,'worker',str(slot),
                                           case['source'],str(dest)],cwd=model_root('streamvln'),env=env,
                                          stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
                running[slot]=proc,case,attempt,dest
            if jobs or running:
                status('running');time.sleep(4)
        final=status('completed' if len(scores)==20 else 'completed_with_skips')
        save(OUT/'summary.json',dict(final,results=scores))
        with (HERE/'README.md').open('a') as f:
            f.write(f"\n已评分 {len(scores)}/20，技术跳过 {len(skipped)}。")
            for k,label in (('current','Astra'),('original','原版')):
                m=final[k]
                f.write(f" {label} SR {m['successes']}/{m['scored']}（{m['sr']:.2%}），平均 SPL {m['mean_spl']:.4f}。" if m['scored'] else f" {label}暂无，已评分 0 条。")
            f.write('\n')
    finally:
        for p,_,_,_ in running.values():
            if p.poll() is None:p.terminate()
        for p,_,_,_ in running.values():p.wait()
        if not (OUT/'summary.json').exists():status('interrupted')

def worker():
    lane,src,dest=int(sys.argv[2]),sys.argv[3],sys.argv[4]
    cpus=sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0,{cpus[(2*(lane+LIMIT)+i)%len(cpus)] for i in (0,1)})
    cred=ROOT/'.env.astra-cf-recovery'
    if cred.stat().st_mode & 0o077:raise PermissionError('Need a private key file (0600)')
    os.environ['RECOVERY_API_KEY']=dict(line.split('=',1) for line in cred.read_text().splitlines() if line)['ASTRA_API_KEY']
    import run_rxr_recovery_harness as harness
    sys.argv=[harness.__file__,'--worker','--case',src,'--output',dest,'--gpu',str(GPU),'--model',MODEL,
              '--effort',EFFORT,'--responses-endpoint',ENDPOINT]
    harness.main()

if __name__=='__main__':
    {'submit':submit,'supervise':supervise,'worker':worker}[sys.argv[1]]()

