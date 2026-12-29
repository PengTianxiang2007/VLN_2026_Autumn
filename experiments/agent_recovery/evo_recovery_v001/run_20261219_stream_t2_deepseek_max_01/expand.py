"""Join the running T2 queue with a second independent supervision service."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'t2_harness'))
import run as harness
from core.evo_recovery.service import local_server
from scripts.evaluate import check_gpu

full = harness.full
main = harness.OUTPUT / HERE.name
extra = main/'extra'
workers = [2, 5, 7]
supervisor = 1


def prepare():
    cfg = full.read(main/'launch.json')
    assert cfg['workers'] == [0, 4, 6] and cfg['qwen_gpu'] == 3
    assert cfg['backend'] == 'deepseek' and cfg['model'] == 'deepseek-flash' and cfg['effort'] == 'max'
    assert len(set(cfg['ids'])) == len(cfg['ids']) == 100
    assert all(full.digest(harness.ROOT / f) == sha for f, sha in cfg['source'].items())
    assert all(full.digest(main/f) == full.digest(HERE/f) for f in ('launch.json','policy.json','episodes.txt'))
    assert not (main/'exit.json').exists() and not extra.exists()
    assert any(not (main/'locks'/key).exists() for key in cfg['ids'])
    cfg.update(workers=workers, qwen_gpu=supervisor, utc=full.now(),
               service_dir=str((extra/'service').relative_to(harness.ROOT/'outputs')),
               parent_sha256=full.digest(main/'launch.json'), extension_sha256=full.digest(Path(__file__)))
    return cfg


def launch(key, cfg):
    assert key
    for gpu in workers:
        check_gpu(gpu, 30000)
    check_gpu(supervisor, 35000)
    extra.mkdir()
    service = extra/'service'
    service.mkdir()
    for name in ('episodes','locks','policy.json','episodes.txt'):
        (extra/name).symlink_to(Path('..')/name)
    assert (extra/'locks').samefile(main/'locks') and (extra/'episodes').samefile(main/'episodes')
    full.update(extra/'launch.json',cfg)
    shutil.copyfile(__file__,extra/'expand.py')
    jobs = []
    try:
        for gpu in workers:
            env = harness.model_environment('streamvln',gpu)
            env.pop('RECOVERY_API_KEY',None)
            env['CUDA_VISIBLE_DEVICES'] = subprocess.check_output(
                ['nvidia-smi','-i',str(gpu),'--query-gpu=uuid','--format=csv,noheader'],text=True).strip()
            cmd = [str(harness.model_python('streamvln')),'-Bu',str(harness.HERE/'run.py'),
                   '_worker',str(extra.relative_to(harness.OUTPUT)),str(gpu)]
            with (extra/f'gpu{gpu}.log').open('xb') as log:
                p = subprocess.Popen(cmd, cwd=harness.model_root('streamvln'), env=env, stdin=subprocess.PIPE,
                                     stdout=log,stderr=subprocess.STDOUT)
            jobs.append(p)
            with p.stdin as stream:
                stream.write((key+'\n').encode())
            print(full.now(),gpu,p.pid)
        with local_server(supervisor,'route53-qwen27b',service,max_seqs=14,
                          kv_bytes=10*1024**3,eager_read=True) as url:
            (service/'port').write_text(str(urlsplit(url).port))
            print(full.now(),'supervisor ready')
            codes = [p.wait() for p in jobs]
    finally:
        for p in jobs:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
    full.update(extra/'exit.json',dict(utc=full.now(),codes=codes,scored=len(list((main/'episodes').glob('*/scored.json')))))


def combined():
    # Wait without holding either service. A launcher can see fewer than 100
    # scores while the other group still owns the last few routes.
    while not (main/'exit.json').exists():
        time.sleep(10)
    codes = [full.read(folder/'exit.json')['codes'] for folder in (main, extra)]
    wanted = set(full.read(main/'launch.json')['ids'])
    scored = set()
    per_gpu = {}
    for f in (main/'episodes').glob('*/scored.json'):
        row = full.read(f)
        key = row['id']
        owner = full.read(main/'locks'/key/'owner.json')
        assert key not in scored and f.parent.name == 'episode-'+key
        assert (row['gpu'],row['pid']) == (owner['gpu'],owner['pid'])
        scored.add(key)
        per_gpu[row['gpu']] = per_gpu.get(row['gpu'],0)+1
    ok = scored == wanted and not any(sum(codes, []))
    full.update(main/'combined.json',dict(utc=full.now(),complete=ok,codes=codes,
                scored=len(scored),per_gpu=per_gpu,missing=sorted(wanted-scored)))
    print(full.now(),len(scored),'scored',ok)
    if not ok:
        raise SystemExit(1)


if __name__ == '__main__':
    os.umask(0o077)
    if sys.argv[1:] == ['--check']:
        print(prepare()['service_dir'])
    else:
        launch(sys.stdin.readline().strip(),prepare())
        combined()
