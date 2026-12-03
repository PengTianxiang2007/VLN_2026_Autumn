"""Serve the four recovery tools to the resident local Qwen, one Habitat instance at a time."""
import hashlib
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
from urllib.request import ProxyHandler, build_opener
import json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import run_rxr_paired_checkpoint_recovery as batch

robot = batch.robot
RUN = batch.RUN.parent/'run_20261201_qwen55_gpu0_01'
OUT = ROOT/'outputs'/RUN
REC = ROOT/'experiments'/RUN
PROFILE = '/mnt/nas/gezuhao/PengTianxiang/codex-qwen27b/gpu0/home'


def launch():
    source = batch.OUT
    previous = robot.read(source/'manifest.json')
    upstream = robot.read(ROOT/'outputs/model_services/qwen27b_gpu0_prefix_verbatim_dual30_02/resident.json')
    port = upstream['port']
    model = 'route53-qwen27b'
    with build_opener(ProxyHandler({})).open(f'http://127.0.0.1:{port}/v1/models',timeout=5) as response:
        assert model in {m['id'] for m in json.load(response)['data']}
    assert len({c['episode_id'] for c in previous['cases']}) == 55
    OUT.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for rel in list(previous['code_sha256']) + ['scripts/run_rxr_local_qwen55.py','scripts/rxr_qwen_responses.py']:
        src = ROOT/rel
        dst = OUT/'source'/rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src,dst)
        hashes[rel] = hashlib.sha256(dst.read_bytes()).hexdigest()
    for pkg in ('scripts','core'):
        (OUT/'source'/pkg/'__init__.py').touch()
    for task in previous['cases']:
        orig = source/'full'/task['case']
        folder = OUT/'full'/task['case']
        folder.mkdir(parents=True)
        plan = robot.read(orig/'plan.json')
        assert plan['movement_budget']==300 and plan['seed']==100
        plan.update(model=model, effort='medium', codex_home=PROFILE)
        robot.save(folder/'plan.json',plan)
        for name in ('checkpoings.json','prompt.txt'):
            shutil.copyfile(orig/name, folder/name)
    manifest = dict(previous, arms=['full'], slots_per_arm=1, model=model, effort='medium',
                    proxy=None, gpu=1, model_gpu=0, upstream_port=port, codex_home=PROFILE,
                    comparator=str(source/'full'), experiment=str(REC), code_sha256=hashes,
                    git_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip())
    robot.save(OUT/'manifest.json',manifest)
    with (OUT/'supervisor.log').open('xb') as log:
        proc=subprocess.Popen([sys.executable,'-Bu',str(OUT/'source/scripts'/Path(__file__).name),
            'supervise',str(OUT)],cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    print('local Qwen supervisor',proc.pid,OUT,flush=True)


def supervise(out):
    manifest=robot.read(out/'manifest.json')
    receipt=out/'adapter_port.txt'
    py=robot.ARCH/'.runtime/crossing_vllm27/bin/python'
    def stop(signum,stack):
        raise SystemExit(128+signum)
    signal.signal(signal.SIGTERM,stop)
    with (out/'adapter.log').open('xb') as log:
        adapter=subprocess.Popen([str(py),'-Bu',str(ROOT/'scripts/rxr_qwen_responses.py'),str(receipt),
            '--gpu0-upstream',str(manifest['upstream_port'])],stdout=log,stderr=subprocess.STDOUT)
    try:
        for _ in range(150):
            if receipt.exists() and receipt.read_text().strip():
                break
            if adapter.poll() is not None:
                raise RuntimeError('Local Responses adapter failed at startup')
            time.sleep(.2)
        port=int(receipt.read_text())
        os.environ['RXR_LOCAL_RESPONSES_URL']=f'http://127.0.0.1:{port}/gpu0/v1'
        robot.save(out/'adapter.json',dict(pid=adapter.pid, url=os.environ['RXR_LOCAL_RESPONSES_URL'],
                                          upstream=manifest['upstream_port']))
        batch.schedule(out)
    finally:
        if adapter.poll() is None:
            adapter.terminate()
        adapter.wait()


if __name__=='__main__':
    if sys.argv[1:] == ['launch']:
        launch()
    elif len(sys.argv)==3 and sys.argv[1]=='supervise':
        supervise(Path(sys.argv[2]))
    else:
        raise SystemExit('Use launch')
