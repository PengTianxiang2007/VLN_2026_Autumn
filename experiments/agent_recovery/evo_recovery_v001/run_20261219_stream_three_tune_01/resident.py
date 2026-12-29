"""User-directed stages. Reuse GPU weights across independent trajectories, not scores or answers."""
from pathlib import Path
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from types import SimpleNamespace

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
PROTO=HERE.parent/'run_20261219_stream_three_modes_01'
FIRST=OUT.parent/PROTO.name
FINAL=OUT.parent/'run_20261219_stream_three_full_01'
SCREEN=OUT.parent/'run_20261218_native_repeat_01'
from quota import read_counter
sys.path[:0]=[str(ROOT),str(PROTO)]
import full
from core.evo_recovery.memory import save
from core.paths import model_python,model_root,model_environment

def location(tag):
    if tag=='final':
        return FINAL
    if tag not in ('t1_pilot','t2_pilot','t3_pilot','t1_expand','t2_expand','t3_expand'):
        raise ValueError('Not an approved stage')
    return OUT/tag

def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def policy(variant):
    assert variant in ('t1','t2','t3')
    v=load(PROTO/'modes.py','three_options')
    if variant!='t1':
        load(HERE/(variant+'.py'),'trial_change').adapt(v)
    assert (v.MODEL,v.EFFORT)==('gpt-6.2-sol','high')
    assert full.read(FIRST/'policy.json')['tools']==v.base.TOOLS
    relay=load(HERE/'relay_agent.py','navigation_relay')
    v.base.BINARY=relay.BINARY
    v.base.run_codex=relay.run_codex
    assert v.base.BINARY==ROOT.parents[2]/'codex-recovery/bin/codex-recovery'
    return v

def freeze(tag):
    dest=location(tag)
    manifest=full.read(FIRST/'launch.json')
    assert len(set(manifest['ids']))==len(manifest['ids'])==100
    if tag=='final':
        variant=full.read(HERE/'selection.json')['variant']
        reference=OUT/(variant+'_expand')
        assert reference.joinpath('policy.json').is_file()
    else:
        variant,part=tag.split('_')
        ids=(SCREEN/'screen'/(part+'.txt')).read_text().split()
        assert len(ids)==len(set(ids))==dict(pilot=8,expand=9)[part]
        allowed=set((SCREEN/'screen/development.txt').read_text().split())
        assert len(allowed)==17 and set(ids)<=allowed
        assert not (set(ids)&set((SCREEN/'reserved_shared/hard_test.txt').read_text().split()))
        assert set(ids)<=set((full.DEV.parent/'run_20261218_m192_01/development.txt').read_text().split())
        manifest['ids']=ids
        reference=OUT/(variant+'_pilot') if part=='expand' else None
    v=policy(variant)
    contract=dict(prompt=v.base.PROMPT,tools=v.base.TOOLS)
    if reference:
        assert contract==full.read(reference/'policy.json')
    paths=[Path(__file__).resolve(),HERE/'nav.sh',HERE/'quota.py',HERE/'relay_agent.py']
    if variant!='t1':
        paths.append(HERE/(variant+'.py'))
    hashes=manifest['source']
    hashes.update({str(p.relative_to(ROOT)):full.digest(p) for p in paths})
    assert all(full.digest(ROOT/f)==h for f,h in hashes.items())
    identity=read_counter()
    manifest.update(recovery_launcher=str(v.base.BINARY),provider='navigation_relay',isolation=identity)
    manifest.update(utc=full.now(),policy=v.SolEpisode.version,tag=tag,variant=variant,
                    commit=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip())
    assert not dest.exists()
    dest.mkdir()
    for name in hashes:
        target=dest/'source'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/name,target)
    shutil.copyfile(FIRST/'source/streamvln_eval_rxr.py',dest/'source/streamvln_eval_rxr.py')
    for f in ['episodes','locks']:
        (dest/f).mkdir()
    save(dest/'policy.json',contract)
    save(dest/'launch.json',manifest)
    (dest/'episodes.txt').write_text('\n'.join(manifest['ids'])+'\n')
    (dest/'frozen.sha256').write_text(''.join(f'{h}  {f}\n' for f,h in hashes.items()))
    print('Locked',tag,manifest['policy'],len(manifest['ids']),full.digest(dest/'policy.json'))

def enter(gpu):
    env=model_environment('streamvln',gpu)
    env['CUDA_VISIBLE_DEVICES']=subprocess.check_output(
        ['nvidia-smi','-i',str(gpu),'--query-gpu=uuid','--format=csv,noheader'],text=True).strip()
    python=str(model_python('streamvln'))
    os.chdir(model_root('streamvln'))
    os.execve(python,[python,'-Bu',str(HERE/'resident.py'),'--worker',str(gpu)],env)

def navigate(gpu):
    from core.evo_recovery.service import reserve
    from core.evo_recovery.habitat import cohort
    from core.evo_recovery.experts import Experts
    from core.evo_recovery.m192_client import LocalReader
    import habitat
    def status(phase,**kwargs):
        full.update(OUT/f'owner-{gpu}.json',dict(phase=phase,pid=os.getpid(),gpu=gpu,utc=full.now(),**kwargs))
    cfg=full.read(FIRST/'launch.json')
    assert gpu in cfg['workers']
    with reserve(gpu,30000):
        status('loading')
        config,ds=cohort(SimpleNamespace(**cfg))
        episodes={str(e.episode_id):e for e in ds.episodes}
        expert=Experts('streamvln',cfg['seed'])
        port=int((full.SERVICE/'port').read_text())
        python=str(ROOT.parents[2]/'env/qwen27b-vllm/bin/python')
        with habitat.Env(config=config,dataset=ds) as env,LocalReader(python,port) as reader:
            while True:
                status('ready')
                tag=input('Stage or quit> ').strip()
                if tag=='quit':
                    break
                if not tag:
                    continue
                dest=location(tag)
                m=full.read(dest/'launch.json')
                assert m['tag']==tag and m['service_dir']==cfg['service_dir']
                assert m['isolation']==read_counter()
                current=SimpleNamespace(episodes=[episodes[i] for i in m['ids']])
                status('running',tag=tag)
                full.OUT=dest
                full.policy=lambda:policy(m['variant'])
                full.worker(gpu,env,expert,reader,m['service_dir'],current)
                if tag=='final':
                    break
    status('closed')

if __name__=='__main__':
    cmd,arg=sys.argv[1:]
    if cmd=='--freeze':
        freeze(arg)
    elif cmd=='--gpu':
        enter(int(arg))
    elif cmd=='--worker':
        navigate(int(arg))
    else:
        raise SystemExit('Use --freeze STAGE or --gpu N')
