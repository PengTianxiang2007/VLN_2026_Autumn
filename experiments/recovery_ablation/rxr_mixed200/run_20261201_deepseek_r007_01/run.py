"""Submit just R007 with the frozen matched inputs and the DeepSeek Codex profile."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys

from scripts import run_rxr_paired_checkpoint_recovery as batch

REC = Path(__file__).resolve().parent
ROOT = batch.ROOT
OUT = ROOT / 'outputs' / REC.relative_to(ROOT / 'experiments')
PROFILE = '/mnt/nas/gezuhao/PengTianxiang/codex-deepseek/home'


def launch():
    old = batch.robot.read(batch.OUT / 'manifest.json')
    task, = (t for t in old['cases'] if t['case'] == 'R007')
    src = batch.OUT / 'full/R007'
    plan = batch.robot.read(src / 'plan.json')
    assert (plan['task']['episode_id'], plan['handoff_frame'], plan['movement_budget'], plan['seed']) == ('837',76,300,100)
    OUT.mkdir(parents=True, exist_ok=False)
    dest = OUT / 'full/R007'
    dest.mkdir(parents=True)
    for name in ('prompt.txt','checkpoings.json'):
        shutil.copyfile(src/name,dest/name)
    plan.update(model='deepseek-flash', effort='max', codex_home=PROFILE)
    batch.robot.save(dest/'plan.json',plan)
    hashes = {}
    for name in ('scripts/run_rxr_paired_checkpoint_recovery.py','scripts/run_rxr_checkpoint_recovery.py',
                 'scripts/run_rxr30_ablation.py','scripts/run_rxr_recovery.py','scripts/vlnverse_robot_mcp.py',
                 'core/codex_client.py', str(Path(__file__).resolve().relative_to(ROOT))):
        copied = OUT/'source'/name
        copied.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT/name, copied)
        hashes[name] = hashlib.sha256(copied.read_bytes()).hexdigest()
    for package in ('scripts','core'):
        (OUT/'source'/package/'__init__.py').touch()
    manifest=dict(old,cases=[task],arms=['full'],slots_per_arm=1,model=plan['model'],effort=plan['effort'],
                  proxy=None,codex_home=PROFILE,experiment=str(REC),code_sha256=hashes,source_full=str(src),
                  git_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip())
    batch.robot.save(OUT/'manifest.json',manifest)
    with (OUT/'supervisor.log').open('xb') as log:
        proc=subprocess.Popen([sys.executable,'-Bu',str(OUT/'source/scripts/run_rxr_paired_checkpoint_recovery.py'),
                              'supervise',str(OUT)],cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,
                              stderr=subprocess.STDOUT,start_new_session=True)
    print('R007 supervisor',proc.pid,flush=True)


if __name__=='__main__':
    launch()
