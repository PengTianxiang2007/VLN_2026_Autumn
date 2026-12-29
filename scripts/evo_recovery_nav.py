"""EvoRecoveryNav. Evaluate one frozen handback policy per episode on OpenNav-100."""
from argparse import ArgumentParser, SUPPRESS
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
import fcntl
import gzip
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / 'experiments/agent_recovery/evo_recovery_v002'
RESULTS = ROOT / 'outputs/agent_recovery/evo_recovery_v002'
BASELINE = EXP / 'reproductions/native_r2.json'
BASELINE_SHA = 'c30ba8de073edb3c679b86c7a350e21f5e01827dcd42ba13792507cbecf3f65e'
DEFAULT = EXP / 'reproductions/G4.json'
SOURCES = {'angle': 'run_20261226_35_scenes', 'release': 'run_20261226_44_reconsider',
           'interface': 'run_20261226_42_interface_train'}
sys.path[:0] = [str(ROOT), str(EXP)]
from core.evo_turnback.arc import threshold, empty, experience, update
from core.evo_continuation.episode import hash_json
from core.evo_reconsider import policy as release
from core.evo_turnback import choice as interface
from core.evo_handback import validate
from core.evo_recovery_nav import EvoRecoveryNav
from scripts.evo_reconsider import run_one as run_release
from core.evo_resume.judge import FrozenJudge, ADAPTER
from core.paths import resource_root
from scripts.evo_workers import enter, freeze, digest, resident, save, utc, claim
from scripts.evo_train_env import segment_only, drop_metrics
from scripts.evo_episodes import read, run_one, once, record_events
from paired import table, compact, compare


def state(path, controller='angle'):
    if controller not in SOURCES:
        raise ValueError('Unknown controller')
    artifact = DEFAULT if controller=='angle' else DEFAULT.with_name(controller+'_G4.json')
    if not path:
        release_info = artifact.with_suffix('.source.json')
        if not artifact.is_file() or not release_info.is_file():
            raise FileNotFoundError('Missing frozen G4 or its manifest. Supply --state zero or an explicit --state file.')
        info = read(release_info)
        if (info.get('source') != SOURCES[controller] or info.get('state') != artifact.name
                or info.get('sha256') != digest(artifact) or info.get('policy') != hash_json(read(artifact))):
            raise ValueError('The default G4 does not match its release manifest. Use --state for custom policies.')
    if controller=='interface':
        return interface.empty() if path == 'zero' else validate(read(Path(path) if path else artifact))
    if controller=='release':
        bank = release.empty() if path == 'zero' else read(Path(path) if path else artifact)
        if not isinstance(bank,dict) or set(bank)!=set(release.CONTEXTS):
            raise ValueError('Expected a release policy with still and cleared records')
        for cell in bank.values():
            if not isinstance(cell,dict) or set(cell)!=set(release.ARMS):
                raise ValueError('Expected D and V in both contexts')
            for pair in cell.values():
                if (not isinstance(pair,list) or len(pair)!=2 or not all(type(x) is int for x in pair)
                        or not 0<=pair[0]<=pair[1]):
                    raise ValueError('Expected [successes, trials] for each release choice')
        return bank
    bank = empty() if path == 'zero' else read(Path(path) if path else artifact)
    if not isinstance(bank, list) or len(bank) != 12 or any(type(x) != int for x in bank):
        raise ValueError('Expected twelve integer counts in the policy file')
    return bank


def setting(bank):
    if isinstance(bank,dict) and 'straight' in bank:
        return dict(controller='interface', decisions={c:interface.prefer(v) for c,v in validate(bank).items()},
                    fixed_turn=90)
    if isinstance(bank,dict):
        return dict(controller='release', decisions={c:release.greedy(bank[c]) for c in release.CONTEXTS})
    return dict(controller='angle', angle=threshold(bank))


def select(ids):
    data = resource_root() / 'assets/StreamVLN/opennav100/rand100.json.gz'
    with gzip.open(data, 'rt') as stream:
        episodes = json.load(stream)['episodes']
    tasks = {str(x['episode_id']): x for x in episodes}
    assert len(tasks) == len(episodes) == 100
    if digest(data) != 'a285d03647fa189947df41479e84e35fc8bfea151962078cfe9b09584473d7f0':
        raise ValueError('The OpenNav-100 file differs from the reference release')
    wanted = set(tasks) if ids is None else set(ids)
    if not wanted or not wanted <= tasks.keys() or (ids and len(wanted) != len(ids)):
        raise ValueError('Expected distinct OpenNav-100 episode IDs')
    return sorted(wanted, key=lambda e: (tasks[e]['scene_id'], int(e))), digest(data)


def register(folder, bank, ids, dataset, name, *, expire_rgb=False):
    # Confirm the baseline artifact is available, without deserializing any task outcomes.
    baseline_path()
    files = [BASELINE, Path(__file__), ROOT/'scripts/evo_moon.py', ROOT/'scripts/evo_episodes.py', ROOT/'scripts/evo_recovery_nav.sh', EXP/'paired.py',
             ROOT/'scripts/evo_train_env.py', ROOT/'backbone/streamvln/streamvln/model/stream_video_vln.py']
    for d in ('evo_turnback', 'evo_resume', 'evo_handoff', 'evo_continuation'):
        files.extend((ROOT/'core'/d).glob('*.py'))
    mode = setting(bank)
    if mode['controller']=='release':
        files.extend((ROOT/'core/evo_reconsider').glob('*.py'))
        files.append(ROOT/'scripts/evo_reconsider.py')
    if mode['controller']=='interface':
        files.extend([ROOT/'core/evo_handback.py',ROOT/'core/evo_recovery_nav.py'])
        if expire_rgb:
            files.append(ROOT/'core/evo_expiry.py')
            mode['expire_rgb']=True
    files.extend(ADAPTER/n for n in ('env.sh','prepare.py','replay.py','upstream.sha256','weights.json'))
    upstream = resource_root() / 'software/opennav-judges/moon'
    source = {str(f.relative_to(upstream)): digest(f) for f in sorted(upstream.rglob('*.py'))}
    if 'monitor/score.py' not in source:
        raise FileNotFoundError('MOON Judge upstream files not found')
    protocol = dict(episodes=ids, seed=100, benchmark='opennav100', budget=500, expert='streamvln',
                    judge='MOON Judge 1500', dataset=dataset, source=source, state=bank,
                    theta=mode.get('angle'), policy=hash_json(bank), controls=None, **mode)
    freeze(folder, files, protocol)
    doc = folder/'README.md'
    if not doc.exists():
        run = read(folder/'launch.json')
        doc.write_text(f'# OpenNav-100 · {name}\n\n{run["utc"]} · {run["git"]} 加 launch.json 所列源码。'
                       f' seed 100，500 步，冻结设置 {mode}，最多一次报警接管，逐题单轨。\n\n'
                       f'在仓库根目录执行下方命令，GPU 为物理卡号。状态文件与输入均在运行前锁定。\n\n'
                       f'    bash scripts/evo_recovery_nav.sh run --gpu GPU --name {name} '
                       f'--controller {mode["controller"]} {"--expire-rgb " if expire_rgb else ""}'
                       f'--state {folder.relative_to(ROOT)}/state.json --ids {" ".join(ids)}\n')
    save(folder/'state.json', bank)


def location(folder, e):
    return folder / 'episodes' / ('episode-' + e)


def baseline_path():
    if not BASELINE.is_file() or digest(BASELINE)!=BASELINE_SHA:
        raise ValueError('Missing or modified native R2 reference. Restore '+str(BASELINE))
    return BASELINE


def finish(folder, ids):
    if not all((location(folder,e)/'scored.json').is_file() for e in ids):
        raise RuntimeError('Incomplete run. Resume the same command before reading the summary.')
    reference = read(baseline_path())
    assert reference['seed']==100 and reference['budget']==500 and reference['expert']=='streamvln'
    manifest = read(folder/'launch.json')['protocol']
    seal = manifest['policy']
    assert hash_json(manifest['state']) == seal and manifest['controls'] is None
    assert manifest['episodes'] == ids
    rows = []
    for e in ids:
        d = read(location(folder,e)/'scored.json')
        assert d['policy'] == seal
        if manifest['controller']=='release':
            assert d['flip'] is False
        assert list(d['outcomes']) == ['live'] and not d.get('aliases')
        q = d['outcomes']['live']
        raw = reference['episodes'][e]
        assert d['eid'] == q['episode_id'] == e
        assert d['seed'] == 100 and raw['instruction'] == hashlib.sha256(d['instruction'].encode()).hexdigest()
        assert q['scene'] == raw['scene']
        seconds = d.get('handback_seconds')
        if seconds is None and d['alarm']:
            seconds = d['decision_seconds'] + q['elapsed']
        rows.append(dict(eid=e,seed=100,scene=q['scene'],native=raw['success'],native_spl=raw['spl'],
                         live=q['success'],live_spl=q['spl'],takeovers=int(d['alarm']),moves=q['moves'],
                         total_moves=q['moves'],since_takeover=seconds,
                         t=d['t'],b=d['b'],h=q['handback'],angle=d.get('angle'),context=d.get('context'),choice=d.get('choice'),
                         counter_seconds=d.get('counter_seconds'),moves_attempted=d['plan'],
                         total_steps=q['steps'],monitor_seconds=d['monitor_seconds'],wall_seconds=d['experiment_seconds'],
                         retries=len(list(location(folder,e).glob('failure-*.json'))),sol_full=None,sol_full_spl=None,
                         sol_full_moves=None,sol_full_seconds=None))
    result = compare(rows,'native','live',ci=True)
    table(folder/'paired.csv',rows)
    save(folder/'summary.json',result)
    description = f"StreamVLN R2 {compact(result['base'])} · EvoRecoveryNav {compact(result['method'])}"
    doc = folder/'README.md'
    if doc.exists() and description not in doc.read_text():
        with doc.open('a') as f:
            f.write(f'\n{utc()} 完成。{description}。Sol 同口径完全接管缺失。逐题表在输出 paired.csv。\n')
    print(description,folder)


def evolve(folder):
    """Read only the selected feedback file after commitments. Never change the input policy in place."""
    p = read(folder/'launch.json')['protocol']
    bank = p['state']
    assert hash_json(bank)==p['policy'] and p['controls'] is None
    events = []
    controller = p['controller']
    assert setting(bank)['controller']==controller
    terminal = controller in ('release','interface')
    for e in p['episodes']:
        ep = location(folder,e)
        if not (ep/'scored.json').is_file():
            raise RuntimeError('Wait for a complete block before updating.')
        q = read(ep/('terminal.json' if terminal else 'actions_only.json'))
        if q is None:
            continue
        if terminal:
            events.append(q)
            continue
        assert set(q)=={'correction','after'} and 1<=len(q['after'])<=32 and 1<=len(q['correction'])<=52
        events.append(experience(**q))
    if controller=='interface':
        learned = deepcopy(bank)
        for v in events:
            if (set(v)!={'context','choice','success'} or v['context'] not in bank
                    or v['choice'] not in bank[v['context']] or type(v['success']) is not int
                    or v['success'] not in (0,1)):
                raise ValueError('Expected one observed handoff and its terminal bit')
            interface.update(learned,[(v['context'],v['choice'],v['success'])])
    else:
        learned = release.update(bank,events) if terminal else update(bank,events)
    save(folder/'next.json',learned)
    counts = Counter(v['context']+'/'+v['choice'] for v in events) if terminal else Counter(k for _,k in events)
    print(setting(bank), '->', setting(learned), dict(counts), folder/'next.json')


def run_interface(world, expert, judge, bank, e, dst, *, expire_rgb=False):
    controller = EvoRecoveryNav
    if expire_rgb:
        from core.evo_expiry import ExpiringNav
        controller = ExpiringNav
    start = time.perf_counter()
    def on_return(event):
        once(dst/'commit.json',event)
    with tempfile.TemporaryDirectory(prefix='evonav-interface-',dir='/tmp') as d:
        try:
            s = controller(Path(d),world(e),expert,judge).run(bank,commit=on_return)
        finally:
            archive = record_events(Path(d),dst)
    assert s['alarm']==(dst/'commit.json').is_file()
    q=s.pop('live')
    feedback = None
    if q['moves']:
        assert read(dst/'commit.json')['arm']==q['selected']
        feedback = dict(context=q['sector'],choice=q['selected'],success=q['success'])
    once(dst/'terminal.json',feedback)
    s.update(outcomes={'live':q},policy=hash_json(bank),handback_seconds=s['takeover_seconds'],
             angle=q.get('angle'),context=q.get('sector'),choice=q['selected'],eid=e,
             experiment_seconds=time.perf_counter()-start,archive=archive)
    save(dst/'scored.json',s)


def run(args, folder):
    bank = state(args.state, args.controller or 'angle')
    ids, dataset = select(args.ids)
    register(folder,bank,ids,dataset,args.name,expire_rgb=args.expire_rgb)
    if not all((location(folder,e)/'scored.json').is_file() for e in ids):
        with ExitStack() as stack:
            with segment_only():
                world, expert, progress = stack.enter_context(resident(args,ids,folder))
            drop_metrics(expert)
            progress('loading_judge')
            judge = stack.enter_context(FrozenJudge(folder/f'judge-{args.gpu}-{os.getpid()}-{time.time_ns()}.log'))
            import torch
            for e in ids:
                dst = location(folder,e)
                with claim(dst) as ok:
                    if not ok:
                        continue
                    progress('running',eid=e,judge=judge.info,**setting(bank))
                    try:
                        if args.controller=='interface':
                            run_interface(world,expert,judge,bank,e,dst,expire_rgb=args.expire_rgb)
                        elif args.controller=='release':
                            # Emit the observed outcome for an explicit offline update. Never explore on test.
                            run_release(world,expert,judge,bank,'open',e,dst,args.gpu,flip=False,train=True)
                        else:
                            run_one(world,expert,judge,bank,'open',e,dst,args.gpu)
                    except Exception as ex:
                        save(dst/f'failure-{time.time_ns()}.json',dict(utc=utc(),error=repr(ex)[:650]))
                        raise
                    torch.cuda.empty_cache()
    finish(folder,ids)


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['run','report','evolve','inspect'])
    p.add_argument('--name',help='Unique output name within reproductions')
    p.add_argument('--gpu',type=int,help='Physical GPU index')
    p.add_argument('--ids',nargs='+',help='Subset of native episode IDs, default all 100')
    p.add_argument('--controller',choices=tuple(SOURCES),
                   help='Learn when to stop turning, whether to rewind, or how to hand back the instruction')
    p.add_argument('--state',help='Path relative to the repository root, or zero. Default frozen train G4.')
    p.add_argument('--expire-rgb',action='store_true',
                   help='Remove temporary PNGs after last use (run --controller interface only)')
    p.add_argument('--worker',action='store_true',help=SUPPRESS)
    p.set_defaults(expert='streamvln')
    args = p.parse_args()
    if args.expire_rgb and (args.mode!='run' or args.controller!='interface'):
        p.error('--expire-rgb requires run --controller interface')
    if args.state and args.state!='zero':
        args.state = str(ROOT/args.state)
    if args.mode=='inspect':
        bank = state(args.state, args.controller or 'angle')
        ids, data = select(args.ids)
        print(json.dumps(dict(**setting(bank),state=bank,policy=hash_json(bank),
                              seed=100,episodes=len(ids),dataset=data),indent=2))
        return
    if not args.name or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}',args.name):
        p.error('Choose a short --name using letters, numbers, _ or -')
    folder = RESULTS/'reproductions'/args.name
    if args.mode=='run':
        if args.gpu is None or args.gpu<0:
            p.error('Select a physical GPU with --gpu')
        enter(Path(__file__).resolve(),args)
        folder.mkdir(parents=True,exist_ok=True)
    elif args.ids or args.state or args.gpu is not None or args.controller:
        p.error('Use only --name with report or evolve')
    elif not (folder/'launch.json').is_file():
        p.error('No run with that name has been recorded')
    with (folder/'run.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.mode=='run':run(args,folder)
        elif args.mode=='report':finish(folder,read(folder/'launch.json')['protocol']['episodes'])
        else:evolve(folder)


if __name__=='__main__':
    main()
