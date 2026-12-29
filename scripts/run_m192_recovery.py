"""M192 + local RGB recovery in Habitat. Supply an owned Qwen vLLM loopback port."""
import argparse
from contextlib import ExitStack
import json
import inspect
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.evo_recovery.experts import Experts
from core.evo_recovery.habitat import World, cohort
from core.evo_recovery.m192_client import LocalReader
from core.evo_recovery.m192_control import RecoveryEpisode
from core.evo_recovery.memory import save
from core.evo_recovery.service import local_server, reserve, terminate
from core.paths import model_environment, model_python, model_root


def parse():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--expert', choices=['asenavln','streamvln'], required=True)
    p.add_argument('--benchmark', choices=['opennav100','r2r','rxr'], default='opennav100')
    p.add_argument('--ids', nargs='+', required=True)
    p.add_argument('--seed', type=int, default=100)
    p.add_argument('--budget', type=int, default=500)
    p.add_argument('--max-moves', type=int, default=24, help='Per intervention. Set 0 for restart only.')
    p.add_argument('--max-interventions', type=int, default=3, help='Set 0 for passive supervision.')
    p.add_argument('--gpu', type=int)
    p.add_argument('--output', type=Path)
    p.add_argument('--check', action='store_true')
    p.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    p.add_argument('--reader-python', default=os.getenv('QWEN_VENV','')+'/bin/python',
                   help='Qwen environment interpreter with xgrammar')
    server = p.add_mutually_exclusive_group()
    server.add_argument('--port', type=int)
    server.add_argument('--qwen-gpu', type=int)
    a=p.parse_args()
    if len(set(a.ids))!=len(a.ids) or not all(i.isdecimal() for i in a.ids):
        p.error('Use distinct decimal episode IDs')
    if a.budget<1 or min(a.max_moves,a.max_interventions)<0:
        p.error('Invalid budget')
    if not a.check:
        if a.gpu is None or not a.output or (a.port is None and a.qwen_gpu is None):
            p.error('Supply --gpu, --output, and --port or --qwen-gpu')
        if a.qwen_gpu==a.gpu:
            p.error('The local Qwen server needs its own GPU')
        if not Path(a.reader_python).is_file() or a.reader_python=='/bin/python':
            p.error('Set --reader-python to the python executable of the Qwen venv')
        a.output=a.output.absolute()
        a.reader_python=os.path.abspath(a.reader_python)
    a.mode='online'
    return a


def main(wrap_reader=None, episode=RecoveryEpisode):
    a=parse()
    if not a.worker:
        env = model_environment(a.expert, a.gpu)
        env['CUDA_VISIBLE_DEVICES'] = '' if a.check else subprocess.check_output(
            ['nvidia-smi','-i',str(a.gpu),'--query-gpu=uuid','--format=csv,noheader'], text=True).strip()
        argv=[str(model_python(a.expert)), '-Bu', str(Path(sys.argv[0]).resolve()), *sys.argv[1:], '--worker']
        if not a.check:
            argv += ['--output',str(a.output),'--reader-python',a.reader_python]
        os.chdir(model_root(a.expert))
        os.execve(argv[0], argv, env)
    cfg, ds=cohort(a)
    if a.check:
        print(f'Checked {len(ds.episodes)} {a.benchmark} episodes for {a.expert}. No inference.')
        return
    import habitat
    signal.signal(signal.SIGTERM, terminate)
    with ExitStack() as stack:
        stack.enter_context(reserve(a.gpu, 16000 if a.expert=='asenavln' else 30000))
        out=a.output
        out.mkdir(parents=True,exist_ok=False)
        if a.qwen_gpu is not None:
            from urllib.parse import urlparse
            url=stack.enter_context(local_server(a.qwen_gpu,'route53-qwen27b',out,
                                                 kv_bytes=10*1024**3,max_seqs=14,eager_read=True))
            a.port=urlparse(url).port
        git=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip()
        controller=Path(inspect.getfile(episode)).resolve()
        save(out/'launch.json',dict(vars(a),output=str(out),version=episode.version,git=git,
             controller_source=controller.name,
             detector='M192',development_reuse=bool(wrap_reader)))
        source=out/'source'
        shutil.copytree(ROOT/'core/evo_recovery',source,ignore=shutil.ignore_patterns('__pycache__'))
        for f in [Path(__file__), ROOT/'core/rxr_handoff.py', ROOT/'backbone/asenavln/vlnverse/adapter.py',
                  ROOT/'backbone/asenavln/rsi.py',ROOT/'backbone/streamvln/streamvln/streamvln_eval_rxr.py']:
            shutil.copyfile(f,source/f.name)
        if Path(sys.argv[0]).resolve() != Path(__file__).resolve():
            shutil.copyfile(sys.argv[0], source/Path(sys.argv[0]).name)
        if not (source/controller.name).exists():
            shutil.copyfile(controller,source/controller.name)
        reader=stack.enter_context(LocalReader(a.reader_python, a.port))
        if wrap_reader:
            reader=wrap_reader(reader)
        expert=Experts(a.expert,a.seed)
        env=stack.enter_context(habitat.Env(config=cfg,dataset=ds))
        for ep in ds.episodes:
            folder=out/('episode-'+str(ep.episode_id))
            row=episode(folder,World(env,ep,a.seed),expert,reader,None,a).run()
            if a.expert == 'streamvln':
                # Drop only idle allocator blocks between variable-length trajectories.
                # All parameters remain resident on the same device.
                import torch
                torch.cuda.empty_cache()
            print(json.dumps({k:row[k] for k in ('episode_id','success','spl','steps','takeovers',
                                                 'external_moves','probes','model_calls','seconds')}),flush=True)


if __name__=='__main__':
    main()
