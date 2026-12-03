"""Submit two independent native RxR evaluation lanes with a frozen paired cohort."""
import collections
import json
import math
import os
from pathlib import Path
import random
import runpy
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.codex_client import now, save, sha256
from core.codex_serial_config import DEFAULTS, snapshot_source
from scripts.run_rxr_recovery import ARCH, REC as RECOVERY_RECORD

REL = Path('reproduction/streamvln_rxr/run_20261127_03_online100_astra62_medium')
OUT = ROOT / 'outputs' / REL
REC = ROOT / 'experiments' / REL
SOURCE = ARCH / 'outputs/reproduction/streamvln_rxr/run_20261123_01'
BACKBONE = ARCH / 'backbone/streamvln'
EVAL = ROOT / 'backbone/streamvln/streamvln/streamvln_eval_rxr.py'
CHECKPOINT = Path('/mnt/nas/gezuhao/shared_dataset/Resource_Peng/models/StreamVLN_R2R_v1_3')
RESOURCES = runpy.run_path(str(ARCH / 'core/paths.py'))


def environment(gpu):
    env = RESOURCES['model_environment']('streamvln', gpu)
    paths = [ROOT, EVAL.parent, EVAL.parent.parent]
    env['PYTHONPATH'] = os.pathsep.join([*map(str, paths), env['PYTHONPATH']])
    env['CUDA_DEVICE_ORDER'] = 'PCI_BUS_ID'
    return env


def command(lane):
    return [str(RESOURCES['model_python']('streamvln')), '-Bu', '-m', 'torch.distributed.run',
            '--standalone', '--nproc_per_node=1', str(EVAL), '--model_path', str(CHECKPOINT),
            '--habitat_config_path', 'config/vln_rxr.yaml', '--eval_split', 'val_unseen',
            '--output_path', str(lane), '--capture_manifest', str(lane/'episodes.json'),
            '--online_full_method']


def cohort():
    old = json.loads((SOURCE/'episodes.json').read_bytes())
    scores = {str(r['episode_id']): r for r in map(json.loads, (SOURCE/'result.json').read_text().splitlines())}
    groups = collections.defaultdict(list)
    for case in old['episodes']:
        row = scores.get(case['episode_id'], {})
        if all(math.isfinite(row.get(k, math.nan)) for k in ('success','spl')):
            groups[case['scene']].append(case)
    size = sum(map(len,groups.values()))
    quota = {s:100*len(v)//size for s,v in groups.items()}
    for s in sorted(groups,key=lambda s:(-(100*len(groups[s])%size),s))[:100-sum(quota.values())]:
        quota[s] += 1
    rng = random.Random(2)
    selected = []
    for s in sorted(groups):
        selected.extend(rng.sample(sorted(groups[s],key=lambda c:int(c['episode_id'])),quota[s]))
    assert len({c['episode_id'] for c in selected}) == 100
    return dict(episodes=selected,sample_seed=2,habitat_seed=old['habitat_config_seed'],scene_counts=quota,
                original={c['episode_id']:{k:scores[c['episode_id']][k] for k in ('success','spl')} for c in selected},
                original_source=str(SOURCE/'result.json'))


def credentials():
    import shlex
    from urllib.parse import urlsplit
    settings = {}
    for line in (ARCH/'.env.easyjev.local').read_text().splitlines():
        parts = shlex.split(line,comments=True)
        if parts[:1] == ['export']:
            parts = parts[1:]
        if len(parts)==1 and '=' in parts[0]:
            k,v = parts[0].split('=',1)
            settings[k] = v
    url = settings['JEV_BASE_URL'].rstrip('/')
    if not url.endswith('/systemone'):
        url += '/systemone' if url.endswith('/v1') else '/v1/systemone'
    if urlsplit(url).scheme!='https' or urlsplit(url).username or urlsplit(url).password or urlsplit(url).query or not settings['JEV_API_KEY']:
        raise ValueError('Invalid JEV configuration')
    return url,settings['JEV_API_KEY']


def lane_worker(gpu):
    lane = OUT/f'gpu{gpu}'
    episodes = json.loads((lane/'assigned.json').read_bytes())['episodes']
    failures = collections.Counter()
    skipped = set()
    env = environment(gpu)
    env['JEV_API_KEY'] = credentials()[1]
    for attempt in range(1,104):
        save(lane/'episodes.json',dict(episodes=[c for c in episodes if c['episode_id'] not in skipped]))
        (lane/'live.json').unlink(missing_ok=True)
        with (lane/f'native_{attempt:03d}.log').open('xb') as log:
            p = subprocess.Popen(command(lane), cwd=BACKBONE, env=env, stdout=log, stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL)
            save(lane/'model_process.json',dict(pid=p.pid,attempt=attempt,gpu=gpu,submitted=now()))
            rc = p.wait()
        if rc==0:
            save(lane/'status.json',dict(phase='finished',technical_skips=sorted(skipped),utc=now()))
            return
        live = lane/'live.json'
        eid = json.loads(live.read_bytes())['episode_id'] if live.exists() else None
        failures[eid] += 1
        if eid is None and failures[eid]>=2:
            break
        if eid is not None and failures[eid]>=2:
            skipped.add(eid)
        save(lane/'status.json',dict(phase='retry',last_episode=eid,exit_code=rc,technical_skips=sorted(skipped),utc=now()))
    save(lane/'status.json',dict(phase='technical_stop',technical_skips=sorted(skipped),utc=now()))
    raise SystemExit(1)


def launch():
    endpoint,_ = credentials()
    native = command(OUT/'gpu0')[0]
    for path in (native, CHECKPOINT/'config.json', BACKBONE/'config/vln_rxr.yaml',
                 ARCH/'.runtime/crossing_vllm27/bin/python', RECOVERY_RECORD/'prompt.txt'):
        if not Path(path).is_file():
            raise FileNotFoundError(path)
    if not shutil.which('node'):
        raise RuntimeError('Node runtime missing')
    subprocess.run([native,'-Bc','from scripts.rxr_online_full import LiveEpisode; import accelerate'],
                   cwd=BACKBONE,env=environment(0),check=True)
    manifest = cohort()
    OUT.mkdir(parents=True,exist_ok=False)
    REC.mkdir(parents=True,exist_ok=True)
    save(OUT/'manifest.json',manifest)
    shutil.copy2(OUT/'manifest.json',REC/'manifest.json')
    snapshot_source(OUT)
    extra = [Path(__file__),EVAL,EVAL.parent/'rxr_capture.py',ROOT/'scripts/rxr_online_full.py',
             ROOT/'scripts/run_rxr_recovery.py',ROOT/'scripts/run_rxr_roundtrip.py',RECOVERY_RECORD/'prompt.txt']
    for path in extra:
        dest=OUT/'source'/path.relative_to(ROOT)
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(path,dest)
    save(OUT/'rxr_source.json',{str(p.relative_to(ROOT)):sha256(p) for p in extra})
    lanes=[]
    for gpu in (0,1):
        lane=OUT/f'gpu{gpu}'
        lane.mkdir()
        save(lane/'config.json',dict(DEFAULTS,model='gpt-6.2-astra',reasoning_effort='medium',
                                      movement_budget=240,jev_endpoint=endpoint))
        save(lane/'assigned.json',dict(episodes=manifest['episodes'][50*gpu:50*(gpu+1)]))
        save(lane/'command.json',command(lane))
        lanes.append(lane)
    jobs={}
    for gpu,lane in enumerate(lanes):
        with (lane/'launcher.log').open('xb') as log:
            p=subprocess.Popen([sys.executable,'-Bu',str(Path(__file__)),'lane',str(gpu)],cwd=ROOT,
                               stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        jobs[str(gpu)] = p.pid
    save(OUT/'launch.json',dict(utc=now(),queue_pids=jobs,total=100,assigned_per_gpu=50))
    print(json.dumps(dict(output=str(OUT),queue_pids=jobs)),flush=True)


if __name__=='__main__':
    if sys.argv[1:] == ['submit']:
        launch()
    elif len(sys.argv)==3 and sys.argv[1]=='lane':
        lane_worker(int(sys.argv[2]))
    else:
        raise SystemExit('Expected submit or lane <gpu>')
