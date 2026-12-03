"""Queue two fresh Astra runs after the DeepSeek recovery experiment."""
from collections import deque
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time

RECORD = Path(__file__).resolve().parent
PROJECT = RECORD.parents[3]
OUT = PROJECT / 'outputs' / RECORD.relative_to(PROJECT / 'experiments')
PREVIOUS = OUT.parent / 'run_20261203_codex_deepseek_tool_v2_max_complete126_01'
FROZEN = OUT.parent / 'run_20261203_codex_deepseek_tool_v2_max_random50_02'
ARMS = ('xhigh', 'low')
MODEL = 'gpt-6.2-astra'
LIMIT = 15
GPU = 1
sys.path.insert(0, str(PROJECT))
from core.paths import model_environment, model_python, model_root


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    tmp.replace(path)


def utc():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare():
    refs = read(PREVIOUS / 'manifest.json')['cases']
    if len(refs) != 126 or len({v['episode_id'] for v in refs.values()}) != 126:
        raise ValueError('Expected 126 unique paired episodes')
    OUT.mkdir(parents=True, exist_ok=False)
    runtime = OUT / 'source'
    shutil.copytree(FROZEN / 'source', runtime, ignore=shutil.ignore_patterns('__pycache__'))
    hashes = read(FROZEN / 'manifest.json')['code_sha256']
    for name, expected in hashes.items():
        if digest(runtime / name) != expected:
            raise ValueError(f'Upstream worker source changed: {name}')
    # Explicitly expose Tool v2 in the same direct MCP mode used by DeepSeek.
    controller = runtime / 'scripts/run_rxr_recovery.py'
    old_flag = """'--disable' if local_qwen or case.get('model') == 'deepseek-flash' else '--enable', 'code_mode_host'"""
    code = controller.read_text()
    if code.count(old_flag) != 1:
        raise ValueError('Unexpected upstream Codex tool configuration')
    controller.write_text(code.replace(old_flag, "'--disable', 'code_mode_host'"))
    shutil.copyfile(__file__, OUT / 'queue.py.snapshot')
    cases = {}
    for case, row in sorted(refs.items()):
        src = Path(row['reference'])
        dest = OUT / 'inputs' / case
        dest.mkdir(parents=True)
        for name in ('prompt.txt', 'checkpoings.json', 'plan.json'):
            shutil.copyfile(src / name, dest / name)
        plan = read(dest / 'plan.json')
        task = plan['task']
        expected = (case, row['episode_id'], 'full', 100, 300, read(dest / 'checkpoings.json')['alarm']['available_at'])
        if (task['case'], task['episode_id'], plan['arm'], plan['seed'], plan['movement_budget'], plan['handoff_frame']) != expected:
            raise ValueError(f'Input mismatch for {case}')
        if row['baseline'] != dict(success=task['baseline_success'], spl=task['baseline_spl']):
            raise ValueError(f'Baseline mismatch for {case}')
        cases[case] = dict(episode_id=row['episode_id'], baseline=row['baseline'], reference=str(src),
                           handoff_frame=plan['handoff_frame'], sha256={p.name:digest(p) for p in dest.iterdir()})
    manifest = dict(model=MODEL, efforts=ARMS, max_concurrent_total=LIMIT, gpu=GPU, seed=100, budget=300,
                    role='full recovery', tool='Tool v2, direct MCP', predecessor=str(PREVIOUS),
                    cli='/mnt/nas/gezuhao/PengTianxiang/codex-bin/codex',
                    codex_home='/mnt/nas/gezuhao/PengTianxiang/.codex', proxy='http://127.0.0.1:7892',
                    cases=cases, source_sha256={name:digest(runtime/name) for name in hashes},
                    upstream_worker=str(FROZEN/'source'), queue_sha256=digest(Path(__file__)),
                    git=subprocess.check_output(['git','rev-parse','HEAD'],cwd=PROJECT,text=True).strip(), created=utc())
    save(OUT / 'manifest.json', manifest)
    save(RECORD / 'selection.json', {c:v['episode_id'] for c,v in cases.items()})


def metrics(rows):
    rows = list(rows)
    n = len(rows)
    wins = sum(int(r['success']) for r in rows)
    return dict(scored=n, successes=wins, sr=wins/n if n else None,
                mean_spl=sum(r['spl'] for r in rows)/n if n else None)


def available_slots(running):
    table = subprocess.check_output(['nvidia-smi','-i',str(GPU)],text=True,timeout=15)
    mem = re.search(r'(\d+)MiB\s*/\s*(\d+)MiB', table)
    if not mem:
        raise ValueError('Cannot determine free GPU memory')
    resident = {int(n) for n in re.findall(r'^\|\s*1\s+\S+\s+\S+\s+(\d+)\s+[CG+]+\s+',table,re.M)}
    own = {p.pid for p,_,_ in running.values()}
    if resident - own:
        return []
    free = int(mem[2]) - int(mem[1])
    # Reserve memory for newly launched workers before their EGL context appears.
    capacity = max(0, (free - 1536)//1400 - len(own-resident))
    used_slots = {slot for _,_,slot in running.values()}
    return sorted(set(range(LIMIT)) - used_slots)[:capacity]


def supervise():
    cases = read(OUT / 'manifest.json')['cases']
    pending = deque((effort, c, 1) for c in cases for effort in ARMS)
    scores = {e:{} for e in ARMS}
    skips = {e:{} for e in ARMS}
    running = {}
    predecessor = None
    def write_status(phase):
        arms = {}
        for e in ARMS:
            arms[e] = dict(current=metrics(scores[e].values()),original=metrics(r['original'] for r in scores[e].values()),
                           queued=sum(arm==e for arm,_,_ in pending), technical_skips=skips[e],
                           active={c:p.pid for (arm,c),(p,_,_) in running.items() if arm==e})
        paired = scores['low'].keys() & scores['xhigh'].keys()
        stat = dict(phase=phase,utc=utc(),supervisor=os.getpid(),limit=LIMIT, predecessor=predecessor,
                    arms=arms,paired={e:metrics(scores[e][c] for c in paired) for e in ARMS},
                    paired_original=metrics(cases[c]['baseline'] for c in paired))
        save(OUT/'status.json',stat)
        return stat
    def stop(sig, frame):
        raise SystemExit(128+sig)
    signal.signal(signal.SIGTERM,stop)
    env = model_environment('streamvln')
    for k in ('CUDA_VISIBLE_DEVICES','OPENAI_API_KEY','OPENAI_BASE_URL','CODEX_API_KEY'):
        env.pop(k,None)
    env['CUDA_DEVICE_ORDER']='PCI_BUS_ID'
    try:
        while True:
            prev=read(PREVIOUS/'status.json')
            predecessor=dict(phase=prev['phase'],scored=prev['scored'],target=prev['target'])
            if prev['phase'] in ('completed','incomplete') and not prev['old_active'] and not prev['extra_active']:
                break
            write_status('waiting_for_deepseek')
            time.sleep(15)
        while pending or running:
            for (effort,c),(proc,d,slot) in list(running.items()):
                rc=proc.poll()
                if rc is None:
                    continue
                del running[effort,c]
                attempt=int(d.name.removeprefix('attempt_'))
                if rc==0 and (d/'result.json').is_file():
                    row=read(d/'result.json')
                    if (row['episode_id'],row['original']) != (cases[c]['episode_id'],cases[c]['baseline']):
                        raise ValueError(f'Unexpected score for {effort}/{c}')
                    save(d.parent/'score.json',dict(row,attempt=attempt))
                    scores[effort][c]=row
                elif attempt<2:
                    pending.append((effort,c,attempt+1))
                else:
                    skips[effort][c]=str(d.relative_to(OUT))
            if pending and len(running)<LIMIT:
                for slot in available_slots(running):
                    if not pending:
                        break
                    effort,c,attempt=pending.popleft()
                    d=OUT/effort/c/f'attempt_{attempt:02d}'
                    d.mkdir(parents=True)
                    src=OUT/'inputs'/c
                    save(d/'plan.json',dict(read(src/'plan.json'),model=MODEL,effort=effort,gpu=GPU,cpu_pair=slot))
                    for name in ('prompt.txt','checkpoings.json'):
                        shutil.copyfile(src/name,d/name)
                    with (d/'worker.log').open('xb') as log:
                        p=subprocess.Popen([str(model_python('streamvln')),'-Bu',str(OUT/'source/run.py'),'worker',str(d)],
                              cwd=model_root('streamvln'),env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
                    running[effort,c]=p,d,slot
            if pending or running:
                write_status('running' if running else 'waiting_for_gpu')
                time.sleep(6)
        final=write_status('completed' if all(len(scores[e])==len(cases) for e in ARMS) else 'completed_with_skips')
        save(OUT/'summary.json',final)
        with (RECORD/'README.md').open('a') as f:
            for e,arm in final['arms'].items():
                f.write(f'\n{e} 技术跳过 {len(arm["technical_skips"])} 例。')
                for key,label in (('current','Astra'),('original','同批原版')):
                    m=arm[key]
                    score=(f"SR {m['successes']}/{m['scored']}（{m['sr']:.2%}），平均 SPL {m['mean_spl']:.4f}"
                           if m['scored'] else '暂无，已评分 0 条')
                    f.write(f'{label} {score}。')
                f.write('\n')
    finally:
        for proc,_,_ in running.values():
            if proc.poll() is None:
                proc.terminate()
        for proc,_,_ in running.values():
            proc.wait()
        if not (OUT/'summary.json').exists():
            write_status('interrupted')


if __name__=='__main__':
    if sys.argv[1]=='submit':
        prepare()
        with (OUT/'supervisor.log').open('xb') as log:
            p=subprocess.Popen([sys.executable,'-Bu',__file__,'supervise'],cwd=PROJECT,stdin=subprocess.DEVNULL,
                               stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        print(f'Queued {len(ARMS)*126} runs, supervisor PID {p.pid}',flush=True)
    elif sys.argv[1]=='supervise':
        supervise()
