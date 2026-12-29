"""Continue the same T2 list after a credential change at episode boundaries."""
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
from types import SimpleNamespace
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'t2_harness'))
import run as h
from core.evo_recovery.service import local_server, terminate
from scripts.evaluate import check_gpu

full = h.full
PREVIOUS = h.OUTPUT/"run_20261219_stream_t2_codebot_sol_high_02"
POOLS = {5: [0,4,6], 1: [2,3,7]}
URL = 'https://codebot.one/v1/responses'
MODEL, EFFORT = 'gpt-6.2-sol', 'high'
os.environ['RECOVERY_RESPONSES_ENDPOINT'] = URL
os.environ.pop('RECOVERY_API_KEY', None)


def prepare():
    os.environ['RECOVERY_API_KEY'] = 'offline-config-only'
    try:
        args = SimpleNamespace(backend='responses', model=MODEL, effort=EFFORT, ids=None,
                               gpus=POOLS[5], supervisor_gpu=5, run_id=HERE.name)
        root, cfg = h.prepare(args)
    finally:
        os.environ.pop('RECOVERY_API_KEY',None)
    assert len(cfg['ids']) == len(set(cfg['ids'])) == 100 and not list((root/'episodes').iterdir())
    assert (root/'episodes.txt').read_bytes() == (h.T2/'episodes.txt').read_bytes()
    cfg['source'][str(Path(__file__).resolve().relative_to(h.ROOT))] = full.digest(Path(__file__))
    shutil.copyfile(__file__,root/'source'/'launch_pool.py')
    prev=full.read(PREVIOUS/'launch.json')
    ledger=full.read(PREVIOUS/'credential-switch.json')
    assert ledger['next_segment']==HERE.name
    assert all(cfg[k]==prev[k] for k in ('ids','model','effort','backend','seed','policy','expert','max_moves','max_interventions','budget','isolation'))
    assert (root/'policy.json').read_bytes()==(PREVIOUS/'policy.json').read_bytes()
    inherited=[k for k in cfg['ids'] if (PREVIOUS/'episodes'/('episode-'+k)/'scored.json').exists()]
    assert inherited==ledger['scored']
    for k in inherited:
        target=PREVIOUS/'episodes'/('episode-'+k)
        result=full.read(target/'result.json')
        score=full.read(target/'scored.json')
        owner=full.read(PREVIOUS/'locks'/k/'owner.json')
        assert score['id']==result['episode_id']==k and score['pid']==owner['pid']
        assert result['version']==cfg['policy'] and result['seed']==cfg['seed']
        (root/'locks'/k).symlink_to(PREVIOUS/'locks'/k, target_is_directory=True)
        (root/'episodes'/target.name).symlink_to(target, target_is_directory=True)
    assert len(list((root/'episodes').glob('*/scored.json')))==len(inherited)
    assert not any((root/'locks'/k).exists() for k in ledger['interrupted'])
    cfg.update(pools=POOLS, label='企业分组', segment='02b', previous=PREVIOUS.name,
               carry_over=inherited, restart_after_switch=ledger['interrupted'])
    (root/'label.txt').write_text(cfg['label']+'\n',encoding='utf-8')
    full.update(root/'launch.json',cfg)
    extra = root/'extra'
    extra.mkdir()
    (extra/'service').mkdir()
    for name in ('episodes','locks','policy.json','episodes.txt'):
        (extra/name).symlink_to(Path('..')/name)
        assert (extra/name).samefile(root/name)
    cfg.update(workers=POOLS[1], qwen_gpu=1, service_dir=str((extra/'service').relative_to(h.ROOT/'outputs')))
    full.update(extra/'launch.json',cfg)
    return root


def spawn(cmd, key, processes, **kwargs):
    p = subprocess.Popen(cmd,stdin=subprocess.PIPE,**kwargs)
    processes.append(p)
    with p.stdin as pipe:
        pipe.write((key+'\n').encode())


def close(processes):
    for p in processes:
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=45)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()


def pool(root, key):
    cfg = full.read(root/'launch.json')
    jobs = []
    service = root/'service'
    try:
        for gpu in cfg['workers']:
            env = h.model_environment('streamvln',gpu)
            env['CUDA_VISIBLE_DEVICES'] = subprocess.check_output(
                ['nvidia-smi','-i',str(gpu),'--query-gpu=uuid','--format=csv,noheader'], text=True).strip()
            with (root/f'gpu{gpu}.log').open('xb') as log:
                spawn([str(h.model_python('streamvln')), '-Bu', __file__, 'worker', str(root), str(gpu)],
                      key,jobs,env=env,cwd=h.model_root('streamvln'),stdout=log,stderr=subprocess.STDOUT)
        with local_server(cfg['qwen_gpu'],'route53-qwen27b',service,max_seqs=14,
                          kv_bytes=10*1024**3,eager_read=True) as url:
            (service/'port').write_text(str(urlsplit(url).port))
            print(full.now(),'supervisor ready',cfg['qwen_gpu'])
            codes=[p.wait() for p in jobs]
    finally:
        close(jobs)
    full.update(root/'pool_exit.json',dict(utc=full.now(), codes=codes))
    if any(codes):
        raise SystemExit(1)


def worker(root,gpu,key):
    cfg = full.read(root/'launch.json')
    assert cfg['isolation']=={'responses':h.connection('responses')}
    assert (cfg['backend'],cfg['model'],cfg['effort']) == ('responses', MODEL, EFFORT)
    full.OUT,full.SERVICE = root,root/'service'
    def policy():
        # The local Qwen reader has already started without the recovery key.
        os.environ['RECOVERY_API_KEY']=key
        return h.configure('responses',MODEL,EFFORT)
    full.policy=policy
    full.read_counter=lambda:None
    full.navigate(gpu)


def launch(key):
    for supervisor,workers in POOLS.items():
        check_gpu(supervisor,35000)
        for gpu in workers:
            check_gpu(gpu,30000)
    root=prepare()
    pools=[]
    try:
        for d in (root,root/'extra'):
            spawn([sys.executable,'-Bu',__file__,'pool',str(d)],key,pools)
        codes=[p.wait() for p in pools]
    finally:
        close(pools)
    wanted=set(full.read(root/'launch.json')['ids'])
    scored={f.parent.name[8:] for f in (root/'episodes').glob('*/scored.json')}
    ok=not any(codes) and scored==wanted
    full.update(root/'exit.json',dict(utc=full.now(),codes=codes,scored=len(scored),
                                     missing=sorted(wanted-scored),complete=ok))
    if not ok:
        raise SystemExit(1)


if __name__=='__main__':
    os.umask(0o077)
    signal.signal(signal.SIGTERM,terminate)
    if sys.argv[1:]==['--check']:
        from tempfile import TemporaryDirectory
        with TemporaryDirectory(prefix='.check-sol-',dir=h.OUTPUT) as d:
            h.OUTPUT=Path(d)
            root=prepare()
            print('Verified offline',len(full.read(root/'launch.json')['ids']),MODEL,EFFORT,POOLS,'carried',full.read(root/'launch.json')['carry_over'])
    else:
        key=sys.stdin.readline().strip()
        if not key: raise ValueError('Expected credential on stdin')
        if len(sys.argv)==1:
            launch(key)
        elif sys.argv[1]=='pool':
            pool(Path(sys.argv[2]),key)
        elif sys.argv[1]=='worker':
            worker(Path(sys.argv[2]),int(sys.argv[3]),key)
        else:
            raise ValueError('Unknown launch mode')
