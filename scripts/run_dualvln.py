"""DualVLN in the online V3-B pool. Native, provisional and repeat share one simulator protocol."""
import argparse
from contextlib import nullcontext
import csv
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT/'backbone/dualvln'
RUNS = ROOT/'experiments/agent_recovery'
REPEAT = RUNS/'api_branch_v002/run_20261230_repeat_open200_01'
V3B = RUNS/'api_branch_v001/run_20261230_v3b_500_01'
sys.path[:0] = [str(ROOT), str(REPEAT)]

from backbone.dualvln.habitat import Navigation, cohort
from backbone.dualvln.policy import DualVLN
from core.paths import resource_root
from core.evo_recovery.mdw_reader import resident_mdw
from core.evo_recovery.runtime import Episode
from core.evo_recovery.service import reserve, terminate
from core.v3b_responses import MODEL, EFFORT
from scripts.evo_workers import digest, freeze, save, utc
from scripts.run_branch_recovery import configuration
from scripts.v3b_pool import broker, workers
from scripts.v3b_pool.sessions import Resident
from scripts import v3b_api_pool
import repeat
import routes

CAP = 15
SCRIPT = Path(__file__).resolve()


def read(path):
    return json.loads(path.read_bytes())


class NativeEpisode(Episode):
    thumbnails = False

    def run(self):
        self.version = 'dualvln_native'
        return super().run()


class NativeAgent:
    """No service, API credential or supervisor is needed for a native control."""
    def __init__(self, *args):
        pass

    def abort(self):
        pass


class Pool(v3b_api_pool.ApiBroker):
    def __init__(self, dest, secret, lanes):
        super().__init__(dest, secret=secret, cap=CAP)
        self.per_card = lanes

    def join(self, tag, group):
        with self.cv:
            lanes = super().join(tag, group)
            for unused in lanes[self.per_card:]:
                self.lane_exit(unused)
            return lanes[:self.per_card]


def configure_driver(mode):
    # These bindings are local to the simulation subprocess. No changes to any
    # of the modules covered by the two deployed controllers' source locks.
    v3b_api_pool.configure(CAP)
    workers.Navigation, workers.cohort = Navigation, cohort
    workers.PooledAgent, workers.PooledEpisode = {
        'native': (NativeAgent, NativeEpisode),
        'provisional': (routes.Agent, v3b_api_pool.ApiEpisode),
        'repeat': (repeat.Agent, repeat.Episode),
    }[mode]


def protocol(args):
    if args.ids is not None:
        ids = args.ids
    elif args.ids_file:
        ids = args.ids_file.read_text().split()
    elif args.benchmark == 'opennav100':
        ids = (REPEAT/'stream_open100/episodes.txt').read_text().split()
    elif args.benchmark == 'rxr':
        ids = (V3B/'stream_rxr150/episodes.txt').read_text().split()
    else:
        raise ValueError('Supply --ids or --ids-file for R2R.')
    if not ids or len(ids) != len(set(ids)) or not all(i.isascii() and i.isdecimal() for i in ids):
        raise ValueError('Expected nonempty unique numeric episode IDs.')
    manifest = read(ADAPTER/'assets.json')
    root = resource_root()
    for path, sha in manifest['files'].items():
        if digest(root/'software/dualvln/upstream'/path) != sha:
            raise ValueError('Changed InternNav source '+path)
    for repo, files in manifest['weights'].items():
        for name, expected in files.items():
            f = root/'models'/repo.split('/')[-1]/name
            if f.stat().st_size != expected['bytes']:
                raise ValueError('Incomplete model asset '+name)
    supervised = args.mode != 'native'
    files = [SCRIPT, *ADAPTER.glob('*.py'), *ADAPTER.glob('*.sh'), ADAPTER/'assets.json',
             ROOT/'backbone/streamvln/config/vln_rxr.yaml', ROOT/'backbone/streamvln/streamvln/rxr_dataset.py',
             *[ROOT/'scripts'/n for n in ('v3b_api_pool.py','run_branch_recovery.py','run_parallel_branch.py')],
             *(ROOT/'scripts/v3b_pool').glob('*.py'), ROOT/'core/v3b_responses.py',
             ROOT/'core/recovery_responses.py', ROOT/'core/recovery_harness.py', ROOT/'core/rsi_harness.py',
             REPEAT/'repeat.py', REPEAT/'routes.py', REPEAT/'prepare.py']
    p = dict(expert='dualvln', benchmark=args.benchmark, ids=ids, seed=100, budget=500,
             variant=args.mode, supervisor_seed=2 if supervised else None, max_interventions=3 if supervised else 0,
             navigation_prompts={}, attention=args.attention, source=manifest['revision'], max_recovery=CAP if supervised else 0,
             workers_per_card=min(len(ids), args.lanes) if supervised else 1, tilt_degrees=-30)
    if supervised:
        _, _, deps = configuration()
        source = V3B/'source_b.json'
        from scripts.run_v3b_transfer import SOURCE
        if digest(source) != SOURCE:
            raise ValueError('Unexpected V3-B prompt manifest')
        inherited = read(source)['protocol']
        if (inherited['model'], inherited['effort']) != (MODEL, EFFORT):
            raise ValueError('Recovery model mismatch')
        prompts = inherited['navigation_prompts'].copy()
        if args.mode == 'repeat':
            prompts['direct'] = (REPEAT/'direct.md').read_text().strip()
        p.update(navigation_prompts=prompts, monitor='MDW fixed10 async, STOP barrier',
                 network='direct', routes=list(routes.ENDPOINTS), model=MODEL, effort=EFFORT,
                 max_external_moves_per_takeover=None, recovery_reads=['spatiotemporal','progress'])
        files.extend([source, REPEAT/'direct.md', *deps])
    return p, files


def settings(p):
    return SimpleNamespace(mode='native' if p['variant']=='native' else 'online',
        **{k:p[k] for k in ('expert','ids','benchmark','seed','budget','max_interventions')})


def drive(args, p, pool, directory):
    configure_driver(p['variant'])
    return workers.drive(args, args.output, settings(p), p['navigation_prompts'], pool, directory)


def worker(args):
    out = args.output
    p = read(out/'launch.json')['protocol']
    directory = Path(os.environ['V3B_POOL_RUNTIME'])
    pool = broker.connect(directory, 'broker')
    args.gpu, args.qwen_gpu = args.gpu[0], args.qwen_gpu[0]
    args.group = 'dualvln_'+p['benchmark']
    if args.lane:
        return drive(args, p, pool, directory)
    work = out/'workers'/args.worker
    with reserve(args.gpu, 26000):
        policy = DualVLN(p['seed'], p['attention'])
        with nullcontext(None) if p['variant']=='native' else resident_mdw(args.qwen_gpu, work, configuration()[1]) as mdw:
            with broker.publish(directory, args.worker, Resident(policy, mdw)):
                save(work/'resident.json', dict(pid=os.getpid(), utc=utc(), expert=p['expert'], gpu=args.gpu,
                    qwen_gpu=args.qwen_gpu if mdw else None, attention=policy.attention,
                    parameters=sum(t.numel() for t in policy.model.parameters()), devices=['cuda:0']))
                return workers.run_lanes(args, work, pool)


def report(out, p, phase):
    rows = []
    for path in (out/'episodes').glob('*/scored.json'):
        result = read(path)['result']
        if result['episode_id'] != path.parent.name or result['seed'] != p['seed'] or result['expert']!='dualvln':
            raise ValueError('Score identity mismatch')
        rows.append({k:result[k] for k in ('episode_id','seed','success','spl','steps','stop_reason','takeovers',
                                          'external_moves','native_calls','seconds')})
    order = {eid:i for i,eid in enumerate(p['ids'])}
    rows.sort(key=lambda r:order[r['episode_id']])
    n = len(rows)
    if n:
        with (out/'scores.tmp').open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        (out/'scores.tmp').replace(out/'scores.csv')
    wins = sum(r['success'] for r in rows)
    state = dict(utc=utc(), phase=phase, variant=p['variant'], benchmark=p['benchmark'], total=len(order), scored=n,
                 success=wins, sr=wins/n if n else None, spl=sum(r['spl'] for r in rows)/n if n else None,
                 technical_interruptions=len(list((out/'episodes').glob('*/attempt-*/failure.json'))))
    save(out/'status.json', state)
    return state


def launch(args, p):
    out = args.output
    native = p['variant']=='native'
    v3b_api_pool.configure(CAP)
    pool = Pool(out, None if native else routes.credentials(), p['workers_per_card'])
    active = {}
    complete = False
    with tempfile.TemporaryDirectory(prefix='dualvln-',dir='/tmp') as tmp:
        directory = Path(tmp)
        (directory/'key').write_bytes(os.urandom(32))
        with broker.publish(directory, 'broker', pool):
            try:
                for gpu, qwen in zip(args.gpu, args.gpu if native else args.qwen_gpu):
                    uid = subprocess.check_output(['nvidia-smi','-i',str(gpu),'--query-gpu=uuid',
                        '--format=csv,noheader'],text=True).strip()
                    tag = f'{gpu}-{qwen}-{time.time_ns()}'
                    work = out/'workers'/tag
                    work.mkdir()
                    cmd = [sys.executable, '-Bu', str(SCRIPT), '--worker',tag,'--gpu',str(gpu),
                           '--qwen-gpu',str(qwen),'--output',str(out)]
                    with (work/'worker.log').open('xb') as log:
                        active[tag] = subprocess.Popen(cmd, env=dict(os.environ, CUDA_VISIBLE_DEVICES=uid,
                            V3B_POOL_RUNTIME=tmp), cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=log)
                last = -1
                while active:
                    for tag,proc in list(active.items()):
                        if proc.poll() is None:
                            continue
                        del active[tag]
                        if proc.returncode:
                            pool.retire(tag, crashed=True)
                            print('See worker logs for', tag, 'exit', proc.returncode, flush=True)
                    status = report(out, p, 'running')
                    if last != status['scored']:
                        print(status,flush=True)
                        last = status['scored']
                    if active:
                        time.sleep(3)
                complete = last == len(p['ids'])
            finally:
                for proc in active.values():
                    if proc.poll() is None:
                        proc.terminate()
                for proc in active.values():
                    proc.wait()
                print(report(out, p, 'complete' if complete else 'interrupted'),flush=True)
    return 0 if complete else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode',choices=['native','provisional','repeat'],default='repeat')
    parser.add_argument('--benchmark',choices=['opennav100','r2r','rxr'],default='opennav100')
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--ids',nargs='+')
    source.add_argument('--ids-file',type=Path)
    parser.add_argument('--gpu',nargs='+',type=int,help='One to four navigation GPU indices')
    parser.add_argument('--qwen-gpu',nargs='+',type=int,help='Corresponding MDW GPU indices')
    parser.add_argument('--output',type=Path)
    parser.add_argument('--attention',choices=['flash_attention_2','sdpa'],default='flash_attention_2')
    parser.add_argument('--lanes',type=int,choices=range(1,5),default=4,help='Simulators per resident, capped at 15 in total')
    parser.add_argument('--check',action='store_true',help='Validate data and dependencies without GPUs or API calls')
    parser.add_argument('--worker',help=argparse.SUPPRESS)
    parser.add_argument('--lane',help=argparse.SUPPRESS)
    args = parser.parse_args()
    os.umask(0o077)
    signal.signal(signal.SIGTERM,terminate)
    if args.worker:
        return worker(args)
    p, files = protocol(args)
    cfg = settings(p)
    _, ds = cohort(cfg)
    if args.check:
        from backbone.dualvln.model import internnav
        internnav()
        configure_driver(p['variant'])
        print('DualVLN',p['variant'],p['benchmark'],len(ds.episodes),'episodes',workers.PooledEpisode.__name__)
        return 0
    if not args.output or not args.gpu or len(args.gpu)>4:
        parser.error('Choose --output and 1 to 4 navigation GPU indices with --gpu')
    if args.mode=='native':
        if args.qwen_gpu:parser.error('Native mode does not use a supervisor.')
    elif len(args.gpu)!=len(args.qwen_gpu or []):
        parser.error('Provide one --qwen-gpu per navigation GPU.')
    devices = args.gpu + (args.qwen_gpu or [])
    if len(set(devices))!=len(devices) or min(devices)<0:
        parser.error('Each GPU index must be distinct and nonnegative.')
    args.output = args.output.resolve()
    for child in ('workers','episodes'):
        (args.output/child).mkdir(parents=True,exist_ok=True)
    with (args.output/'dispatcher.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        freeze(args.output,files,p)
        if report(args.output,p,'ready')['scored']==len(p['ids']):
            report(args.output,p,'complete')
            return 0
        return launch(args,p)


if __name__=='__main__':
    sys.exit(main())
