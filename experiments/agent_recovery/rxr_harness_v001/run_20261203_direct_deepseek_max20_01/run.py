"""Twenty matched RxR episodes, ten independent direct-API harness workers."""
from collections import deque
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import random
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

OUT = ROOT / 'outputs' / HERE.relative_to(ROOT / 'experiments')
ASTRA = HERE.parent / 'run_20261203_codex_astra_tool_v2_xhigh_low126_02'
INPUTS = OUT.parent / ASTRA.name / 'inputs'
SAMPLE = ASTRA / 'exports/deepseek_astra30_20261203_01/sample.json'
GPU, LIMIT, SEED = 1, 10, 20261203
def read(p):
    return json.loads(p.read_bytes())

def save(p, obj):
    tmp = p.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+'\n')
    tmp.replace(p)

def now():
    return datetime.now(timezone.utc).isoformat()

def metrics(rows):
    rows = list(rows)
    n = len(rows)
    k = sum(int(r['success']) for r in rows)
    return dict(scored=n, successes=k, sr=k/n if n else None,
                mean_spl=sum(r['spl'] for r in rows)/n if n else None)

def submit():
    check_gpu(GPU, 14500, False)
    table=subprocess.check_output(['nvidia-smi','-i',str(GPU)],text=True)
    if re.search(r'^\|\s*1\s+\S+\s+\S+\s+\d+\s+[CG+]+\s+',table,re.M):
        raise RuntimeError('GPU 1 has an active compute or graphics process')
    rows=sorted(read(SAMPLE)['cases'],key=lambda r:r['case'])
    chosen=random.Random(SEED).sample(rows,20)
    assert len(rows)==30 and len({r['eid'] for r in chosen})==20
    selected=[]
    for r in chosen:
        case=r['case']
        plan=read(INPUTS/case/'plan.json')
        assert (plan['task']['episode_id'],plan['seed'],plan['handoff_frame'])==(r['eid'],100,r['alarm'])
        selected.append(dict(case=case, episode_id=r['eid'], original={k:r['original'][k] for k in ('success','spl')},
                             handoff=r['alarm'], source=str(INPUTS/case)))
    OUT.mkdir(parents=True,exist_ok=False)
    plan=dict(source_pool=str(SAMPLE),selection_seed=SEED,seed=100,model='deepseek-flash',effort='max',
              tools='Tool v2',gpu=GPU,max_concurrent=LIMIT,key_slots=5,endpoint='https://api.deepseek.com/chat/completions',
              source_sha256={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in
                (Path(__file__).resolve(),ROOT/'scripts/run_rxr_recovery_harness.py',ROOT/'core/recovery_harness.py')},
              git=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip(),
              cases=selected,submitted=now())
    save(HERE/'selection.json',plan);save(OUT/'manifest.json',plan)
    with (OUT/'supervisor.log').open('xb') as log:
        proc=subprocess.Popen([sys.executable,'-Bu',__file__,'supervise'],cwd=ROOT,stdin=subprocess.DEVNULL,
                             stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    print('Supervisor',proc.pid,OUT,flush=True)

def supervise():
    rows=read(OUT/'manifest.json')['cases']
    pending=deque((r,1) for r in rows)
    active={};scored={};skips={}
    env=model_environment('streamvln')
    env.pop('CUDA_VISIBLE_DEVICES',None)
    env.pop('DEEPSEEK_API_KEY',None)
    env.update(CUDA_DEVICE_ORDER='PCI_BUS_ID', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')
    def write(phase):
        status=dict(utc=now(),phase=phase,supervisor=os.getpid(),active={i:{'case':v[1]['case'],'pid':v[0].pid,'key_slot':i%5+1}
                     for i,v in active.items()},queued=len(pending),technical_skips=skips,
                     current=metrics(scored.values()),original=metrics(r['original'] for r in scored.values()))
        save(OUT/'status.json',status)
        return status
    def stop(sig,_):
        raise SystemExit(128+sig)
    signal.signal(signal.SIGTERM,stop)
    try:
        while pending or active:
            for lane,(p,r,attempt,folder) in list(active.items()):
                code=p.poll()
                if code is None:continue
                del active[lane]
                if code==0 and (folder/'result.json').exists():
                    result=read(folder/'result.json')
                    assert (result['episode_id'],result['seed'],result['original'])==(r['episode_id'],100,r['original'])
                    scored[r['case']]=result
                    save(folder.parent/'score.json',dict(result,attempt=attempt))
                elif attempt==1:
                    pending.append((r,2))
                else:
                    skips[r['case']]=str(folder.relative_to(OUT))
            for lane in range(LIMIT):
                if not pending:break
                if lane in active:continue
                r,attempt=pending.popleft()
                base=OUT/'full'/r['case'];base.mkdir(exist_ok=True,parents=True)
                folder=base/f'attempt_{attempt:02d}'
                with (base/f'worker_{attempt:02d}.log').open('xb') as log:
                    proc=subprocess.Popen([str(model_python('streamvln')),'-Bu',__file__,'worker',str(lane),
                                          r['source'],str(folder)],cwd=model_root('streamvln'),env=env,
                                          stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
                active[lane]=proc,r,attempt,folder
            if pending or active:
                write('running');time.sleep(4)
        final=write('completed' if len(scored)==20 else 'completed_with_skips')
        save(OUT/'summary.json',dict(final,results=scored))
        with (HERE/'README.md').open('a') as f:
            f.write(f"\n最终正式评分 {len(scored)}/20，技术跳过 {len(skips)} 例。")
            for key,label in (('current','自建 harness'),('original','原版')):
                m=final[key]
                f.write(f" {label} SR {m['successes']}/{m['scored']}（{m['sr']:.2%}），平均 SPL {m['mean_spl']:.4f}。" if m['scored'] else f" {label}暂无，已评分 0 条。")
            f.write('\n')
    finally:
        for proc,_,_,_ in active.values():
            if proc.poll() is None:proc.terminate()
        for proc,_,_,_ in active.values():proc.wait()
        if not (OUT/'summary.json').exists():write('interrupted')

def worker():
    lane,src,dest=int(sys.argv[2]),sys.argv[3],sys.argv[4]
    cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[(lane*2+i)%len(cpus)] for i in (0,1)})
    key_slot=lane%5+1
    config=ROOT/'.env.deepseek-recovery'
    if config.stat().st_mode & 0o077:raise PermissionError('Need a private key file (0600)')
    keys=dict(line.split('=',1) for line in config.read_text().splitlines() if line)
    os.environ['DEEPSEEK_API_KEY']=keys[f'DEEPSEEK_API_KEY_{key_slot}']
    del keys
    import run_rxr_recovery_harness as harness
    sys.argv=[harness.__file__,'--worker','--case',src,'--output',dest,'--gpu',str(GPU),'--model','deepseek-flash','--effort','max']
    harness.main()

if __name__=='__main__':
    {'submit':submit,'supervise':supervise,'worker':worker}[sys.argv[1]]()

