"""One fresh trajectory per manifest entry. Independent simulators share only weights/services and the queue."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback
from types import SimpleNamespace

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
DEV=HERE.parent/'run_20261218_sol_filtered_01'
BASE=HERE.parent/'run_20261218_m192_sol_high_01'
RPC=HERE.parents[1]/'rxr_harness_v001/run_20261211_codex_sol_low_handoff_w0fail20_rsi10_ext_01'
sys.path[:0]=[str(ROOT),str(HERE)]
from core.evo_recovery.memory import save
from core.paths import resource_root, model_root
from quota import read_counter

def now():
    return time.strftime('%FT%TZ',time.gmtime())

def read(file):
    return json.loads(file.read_bytes())

def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()

def update(file, data):
    tmp=file.with_name(file.name+f'.{os.getpid()}.tmp')
    tmp.write_text(json.dumps(data,indent=2)+'\n')
    tmp.replace(file)

def policy():
    spec=importlib.util.spec_from_file_location('frozen_compact',DEV/'sol02.py')
    v=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    assert (v.MODEL,v.EFFORT)==('gpt-6.2-sol','high')
    return v

def freeze():
    assert not (OUT/'launch.json').exists()
    source=resource_root()/'assets/StreamVLN/opennav100/episodes.json'
    entries=read(source)['episodes']
    ids=[str(e['episode_id']) for e in sorted(entries,key=lambda e:e['scene_id'])]
    assert len(ids)==len(set(ids))==100
    # Pin exact controller code used by both completed V2 screens.
    dev=OUT.parent/DEV.name
    for filename in [DEV/'sol02.py',BASE/'run.py']:
        assert filename.read_bytes()==(dev/'sol02/source'/filename.name).read_bytes()
    assert (DEV/'sol02.py').read_bytes()==(dev/'sol00/source/sol00.py').read_bytes()
    v=policy()
    paths=[DEV/'sol02.py',BASE/'run.py',RPC/'codex_agent.py',ROOT/'core/rxr_handoff.py',
           *sorted((ROOT/'core/evo_recovery').glob('*.py')), *sorted(HERE.glob('*.py'))]
    hashes={str(p.relative_to(ROOT)):digest(p) for p in paths}
    for p in paths:
        dest=OUT/'source'/p.relative_to(ROOT)
        dest.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(p,dest)
    ev=model_root('streamvln')/'streamvln/streamvln_eval_rxr.py'
    shutil.copyfile(ev,OUT/'source'/ev.name)
    (OUT/'episodes').mkdir(exist_ok=True)
    (OUT/'locks').mkdir(exist_ok=True)
    save(OUT/'policy.json',dict(prompt=v.base.PROMPT,tools=v.base.TOOLS))
    save(OUT/'launch.json',dict(utc=now(),commit=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip(),
        manifest_sha256=digest(source),ids=ids,policy=v.SolEpisode.version,model=v.MODEL,effort=v.EFFORT,
        expert='streamvln',seed=100,supervisor='Qwen3.8-27B-FP8',monitor='M192',monitor_seed=2,
        benchmark='opennav100',mode='online',budget=500,max_interventions=3,max_moves=24,
        workers=[0,5,7],qwen_gpu=1,supervision_after_handoff=True,rsi=False,source=hashes,
        evaluator_sha256=digest(ev),quota_stop_used=78))
    (HERE/'episodes.txt').write_text('\n'.join(ids)+'\n')
    (HERE/'frozen.sha256').write_text(''.join(f'{h}  {p}\n' for p,h in hashes.items()))
    print('FROZEN',len(ids),v.SolEpisode.version,hashes[str((DEV/'sol02.py').relative_to(ROOT))])

def worker(gpu, env, expert, reader, service):
    import torch
    from core.evo_recovery.habitat import World, cohort
    manifest=read(OUT/'launch.json')
    state=OUT/f'gpu{gpu}.json'
    current=None
    def status(phase, **kw):
        update(state,dict(utc=now(),phase=phase,gpu=gpu,pid=os.getpid(),current=current,service=service,**kw))
    def check_quota():
        # Never change policy mid-run if the account would be close to its reserve.
        while True:
            try:
                usage=read_counter()
                if usage['used'] < manifest['quota_stop_used']:
                    return
                status('quota_hold',used=usage['used'])
            except Exception as exc:
                status('quota_unavailable',error=type(exc).__name__)
            time.sleep(60)
    status('checking_frozen_source')
    try:
        assert gpu in manifest['workers'] and torch.cuda.is_available()
        assert all(digest(ROOT/name)==sha for name,sha in manifest['source'].items())
        assert digest(model_root('streamvln')/'streamvln/streamvln_eval_rxr.py')==manifest['evaluator_sha256']
        v=policy()
        assert v.SolEpisode.version == manifest['policy']
        assert read(OUT/'policy.json')==dict(prompt=v.base.PROMPT,tools=v.base.TOOLS)
        cfg=SimpleNamespace(**{k:manifest[k] for k in ['mode','expert','benchmark','ids','budget','seed',
                                                      'max_interventions','max_moves']})
        _,ds=cohort(cfg)
        assert [str(e.episode_id) for e in ds.episodes]==cfg.ids
        # Keep usage checks outside of the controller. No score or quota is returned to the model.
        original=v.base.run_codex
        def checked(*a,**kw):
            check_quota()
            return original(*a,**kw)
        v.base.run_codex=checked
        for episode in ds.episodes:
            key=str(episode.episode_id)
            root=OUT/'episodes'/('episode-'+key)
            try:
                (OUT/'locks'/key).mkdir()
            except FileExistsError:
                continue
            current=key
            assert not root.exists()
            save(OUT/'locks'/key/'owner.json',dict(gpu=gpu,pid=os.getpid(),utc=now()))
            status('running')
            assert expert.slots==set(range(3))
            model=v.SolEpisode(root,World(env,episode,cfg.seed),expert,reader,None,cfg)
            model.run()
            assert expert.slots==set(range(3))
            result=read(root/'result.json')
            assert result['episode_id']==key and result['seed']==100 and result['mode']=='online'
            assert result['version']==manifest['policy'] and not result['branch']
            assert result['steps']<=cfg.budget and result['takeovers']<=cfg.max_interventions
            save(root/'scored.json',dict(gpu=gpu,pid=os.getpid(),utc=now(),id=key))
            del model
            torch.cuda.empty_cache()
            current=None
        status('complete')
    except BaseException as e:
        status('failed',error=str(e)[:450])
        (OUT/f'error-{gpu}-{time.time_ns()}.log').write_text(traceback.format_exc())
        raise

if __name__=='__main__':
    if sys.argv[1:]==['--freeze']:
        freeze()
    else:
        raise SystemExit('Use --freeze once, then start the warm workers.')
