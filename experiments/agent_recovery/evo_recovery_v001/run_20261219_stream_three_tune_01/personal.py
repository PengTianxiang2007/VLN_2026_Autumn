"""Later stages via the user's original CLI. Pause new calls before the 5% reserve."""
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import resident as run
from resident import ROOT, HERE, OUT, PROTO, FIRST, SCREEN, full, save, load, location

CLI=ROOT.parents[1]/'bin/codex-peng'
RESERVE=5
PAUSE_AT=RESERVE+1


def identity():
    assert CLI.is_file() and os.access(CLI,os.X_OK)
    assert not os.environ.get('PENG_RECOVERY_RELAY_KEY')
    return {'codex-peng':full.digest(CLI)}


def remaining():
    # Read the most constrained window. The child only calls account/rateLimits/read.
    with (OUT/'personal_usage.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        data=json.loads(subprocess.check_output(
            ['/usr/bin/python3','-B',str(PROTO/'quota.py'),'--read'],timeout=28,text=True))
        used=data['used']
        if not isinstance(used,(int,float)) or not 0<=used<=100:
            raise ValueError('Invalid quota response')
        with (OUT/'personal_usage.jsonl').open('a') as log:
            print(json.dumps(dict(utc=data['utc'],used=used,pid=os.getpid())),file=log,flush=True)
        return 100-used


def wait_for_quota(gpu):
    path=full.OUT/f'gpu{gpu}.json'
    paused=False
    while True:
        try:
            left=remaining()
        except (subprocess.SubprocessError,ValueError,KeyError,OSError):
            left=None
        state=full.read(path)
        assert state['pid']==os.getpid()
        if left is not None and left>PAUSE_AT:
            if paused:
                state.pop('quota_remaining',None)
                full.update(path,dict(state,utc=full.now(),phase='running'))
            return
        full.update(path,dict(state,utc=full.now(),phase=('quota_hold' if left is not None else 'quota_unavailable'),
                             quota_remaining=left))
        paused=True
        time.sleep(60 if left is not None else 15)


def policy(variant,gpu=None):
    assert variant in ('t1','t2','t3')
    v=load(PROTO/'modes.py','three_options')
    if variant!='t1':
        load(HERE/(variant+'.py'),'trial_change').adapt(v)
    assert (v.MODEL,v.EFFORT)==('gpt-6.2-sol','high')
    assert v.base.BINARY==CLI
    assert v.base.run_codex.__module__=='codex_agent'
    original=v.base.run_codex
    def checked(*args,**kw):
        if gpu is None or kw.get('launcher')!=CLI or (kw.get('model'),kw.get('effort'))!=(v.MODEL,v.EFFORT):
            raise RuntimeError('Incorrect Recovery launcher or model')
        m=full.read(full.OUT/'launch.json')
        assert m['provider']=='codex_peng' and m['isolation']==identity()
        wait_for_quota(gpu)
        return original(*args,**kw)
    v.base.run_codex=checked
    return v


def freeze(tag):
    if tag not in ('t2_expand','t3_expand','final'):
        raise ValueError('Unsupported personal-account stage')
    dest=location(tag)
    assert not dest.exists()
    m=full.read(FIRST/'launch.json')
    assert len(set(m['ids']))==len(m['ids'])==100
    if tag=='final':
        variant=full.read(HERE/'selection.json')['variant']
        ref=OUT/(variant+'_expand')
    else:
        variant=tag.split('_')[0]
        ref=OUT/(variant+'_pilot')
        ids=(SCREEN/'screen/expand.txt').read_text().split()
        assert len(set(ids))==len(ids)==9
        assert set(ids)<=set((SCREEN/'screen/development.txt').read_text().split())
        assert not set(ids)&set((SCREEN/'reserved_shared/hard_test.txt').read_text().split())
        assert not set(ids)&set((ref/'episodes.txt').read_text().split())
        assert ids==full.read(OUT/'t1_expand/launch.json')['ids']
        m['ids']=ids
    v=policy(variant)
    contract=dict(prompt=v.base.PROMPT,tools=v.base.TOOLS)
    assert contract==full.read(ref/'policy.json')
    paths=[Path(__file__).resolve(),HERE/'account.sh',HERE/'resident.py',HERE/'quota.py']
    if variant in ('t2','t3'):
        paths.append(HERE/'t2.py')
    if variant=='t3':
        paths.append(HERE/'t3.py')
    hashes=m['source']
    hashes.update({str(p.relative_to(ROOT)):full.digest(p) for p in paths})
    assert all(full.digest(ROOT/f)==h for f,h in hashes.items())
    m.update(utc=full.now(),policy=v.SolEpisode.version,tag=tag,variant=variant,
             provider='codex_peng',recovery_launcher=str(CLI),isolation=identity(),
             reserve_percent=RESERVE,pause_at_remaining=PAUSE_AT,
             commit=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip())
    dest.mkdir()
    for name in hashes:
        target=dest/'source'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/name,target)
    shutil.copyfile(FIRST/'source/streamvln_eval_rxr.py',dest/'source/streamvln_eval_rxr.py')
    for sub in ('episodes','locks'):
        (dest/sub).mkdir()
    save(dest/'launch.json',m)
    save(dest/'policy.json',contract)
    (dest/'episodes.txt').write_text('\n'.join(m['ids'])+'\n')
    (dest/'frozen.sha256').write_text(''.join(f'{h}  {f}\n' for f,h in hashes.items()))
    print('Locked personal',tag,m['policy'],len(m['ids']),full.digest(dest/'policy.json'))


def enter(gpu):
    env=run.model_environment('streamvln',gpu)
    env['CUDA_VISIBLE_DEVICES']=subprocess.check_output(
        ['nvidia-smi','-i',str(gpu),'--query-gpu=uuid','--format=csv,noheader'],text=True).strip()
    py=str(run.model_python('streamvln'))
    os.chdir(run.model_root('streamvln'))
    os.execve(py,[py,'-Bu',str(HERE/'personal.py'),'--worker',str(gpu)],env)


if __name__=='__main__':
    cmd,arg=sys.argv[1:]
    if cmd=='--freeze':
        freeze(arg)
    elif cmd=='--gpu':
        enter(int(arg))
    elif cmd=='--worker':
        gpu=int(arg)
        run.read_counter=full.read_counter=identity
        run.policy=lambda variant:policy(variant,gpu)
        run.navigate(gpu)
    else:
        raise SystemExit('Use --freeze STAGE or --gpu N')
