"""Run native StreamVLN on the frozen NavGPT3 RxR cohort and record every action boundary."""
import argparse
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import statistics
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from time import perf_counter

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
OUT = PROJECT / 'outputs' / HERE.relative_to(PROJECT / 'experiments')
PLAN = HERE.parents[1] / 'navgpt3_rxr/run_20261207_paired300_01/episodes.json'
VIEWS = ('front', 'right', 'back', 'left')
ACTIONS = ('STOP', 'MOVE_FORWARD', 'TURN_LEFT', 'TURN_RIGHT')
sys.path.insert(0, str(PROJECT))
from core.paths import ensure_data_links, model_environment, model_root, resource_root
from scripts.run_rxr_roundtrip import pose, save


def now():
    return datetime.now(timezone.utc).isoformat()


def select_gpu(requested):
    rows = subprocess.check_output(['nvidia-smi', '--query-gpu=index,uuid,memory.free,utilization.gpu',
                                    '--format=csv,noheader,nounits'], text=True)
    choices = []
    for row in rows.splitlines():
        index, uuid, free, util = [s.strip() for s in row.split(',')]
        index, free, util = int(index), int(free), int(util)
        if (index == requested if requested is not None else index != 6) and free >= 22000:
            choices.append((free, -util, index, uuid))
    if not choices:
        raise RuntimeError('No second GPU with 22000 MiB available')
    for free, neg_util, index, uuid in sorted(choices, reverse=True):
        lock = open(f'/tmp/vln_2026_gpu_{index}.lock', 'a')
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            lock.close()
            continue
        return lock, dict(index=index, uuid=uuid, free_mib=free, utilization_pct=-neg_util)
    raise RuntimeError('Eligible cards are already locked by project jobs')


def setup_environment(gpu):
    env = model_environment('streamvln')
    env.update(CUDA_VISIBLE_DEVICES=gpu['uuid'], CUDA_DEVICE_ORDER='PCI_BUS_ID', MKL_NUM_THREADS='2',
               TOKENIZERS_PARALLELISM='false')
    os.environ.update(env)
    sys.path[:0] = env['PYTHONPATH'].split(os.pathsep)
    ensure_data_links('streamvln', 'rxr')
    # The upstream config refers to google/siglip-so400m-patch14-384. Resolve it
    # offline, without modifying the shared checkpoint or copying its weights.
    work = OUT / 'work'
    (work / 'google').mkdir(parents=True, exist_ok=True)
    for link, target in [(work / 'data', model_root('streamvln') / 'data'),
                         (work / 'google/siglip-so400m-patch14-384', resource_root() / 'models/siglip-so400m-patch14-384')]:
        if not link.is_symlink():
            link.symlink_to(target, target_is_directory=True)
        if not link.is_dir() or link.resolve() != target.resolve():
            raise RuntimeError(f'Invalid local resource: {link}')
    os.chdir(work)


def capture_pose(state):
    p = pose(state)
    x, y, z, w = p['quaternion_xyzw']
    return dict(position=p['xyz'], rotation_wxyz=[w, x, y, z], heading_rad=math.radians(p['yaw_deg']))


def make_environment(evaluator, plan):
    import habitat
    from habitat.config.default_structured_configs import ThirdRGBSensorConfig
    config = evaluator.config
    with habitat.config.read_write(config):
        config.habitat.seed = plan['seed']
        sensors = config.habitat.simulator.agents.main_agent.sim_sensors
        for name, yaw in zip(VIEWS, (0, 3*math.pi/2, math.pi, math.pi/2)):
            sensors['capture_' + name] = ThirdRGBSensorConfig(uuid='capture_' + name,
                width=400, height=400, hfov=120, position=[0., 1.25, 0.], orientation=[0., yaw, 0.])
    ds_cfg = config.habitat.dataset
    dataset = habitat.make_dataset(ds_cfg.type, config=ds_cfg)
    by_id = {ep.episode_id: ep for ep in dataset.episodes}
    selected = []
    for ref in plan['episodes']:
        ep = by_id[ref['episode_id']]
        if (Path(ep.scene_id).stem, str(ep.trajectory_id), ep.info['language']) != (
                ref['scene'], str(ref['trajectory_id']), ref['language']):
            raise ValueError(f'Wrong pairing for {ep.episode_id}')
        selected.append(ep)
    dataset.episodes = selected
    env = habitat.Env(config=config, dataset=dataset)
    env.seed(plan['seed'])
    return env, selected


def record_frame(folder, trace, env, obs, step, action, start, policy_s, env_s):
    from PIL import Image
    tick = perf_counter()
    stamp = now()
    state = env.sim.get_agent_state()
    images = {v: f'{v}/{step:04d}.png' for v in VIEWS}
    native = f'policy_front/{step:04d}.png'
    for sensor, filename in [('capture_' + v, images[v]) for v in VIEWS] + [('rgb', native)]:
        Image.fromarray(obs[sensor]).save(folder / filename, compress_level=2)
    elapsed = perf_counter() - tick
    row = dict(step=step, utc=stamp, elapsed_s=tick-start, terminal=bool(env.episode_over),
               pose=capture_pose(state), camera=capture_pose(state.sensor_states['rgb']),
               images=images, policy_front=native, action=None if action is None else ACTIONS[action],
               action_id=action, policy_s=policy_s, environment_action_s=env_s, observation_record_s=elapsed)
    trace.write(json.dumps(row, allow_nan=False) + '\n')
    return row


def episode(evaluator, env, ep, ref, index, intrinsic, seed, output=OUT):
    from rxr_metrics import normalized_dtw
    start = perf_counter()
    parent = output / 'capture' / ep.episode_id
    parent.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=parent, prefix='attempt_'))
    for v in (*VIEWS, 'policy_front'):
        (folder/v).mkdir()
    save(OUT/'active.json', dict(phase='navigating' if output == OUT else 'timing_replay', index=index,
                                 episode_id=ep.episode_id, capture=str(folder.relative_to(OUT)), started_at=now()))
    save(folder/'episode.json', dict(episode_id=ep.episode_id, scene=ref['scene'], seed=seed,
         trajectory_id=ep.trajectory_id, language=ep.info['language'], instruction=ep.instruction.instruction_text,
         start_position=ep.start_position, start_rotation_xyzw=ep.start_rotation,
         goals=[g.position for g in ep.goals], started_at=now()))
    evaluator.model.reset_for_env(0)
    env.current_episode = ep
    obs = env.reset()
    policy = evaluator.policy_segment(env, obs, ep.instruction.instruction_text, 0, intrinsic)
    path = []
    policy_total = env_total = record_total = 0.0
    policy_s = env_s = 0.0
    step = 0
    action = None
    try:
        with (folder/'trace.jsonl').open('x', buffering=1) as trace:
            while True:
                row = record_frame(folder, trace, env, obs, step, action, start, policy_s, env_s)
                record_total += row['observation_record_s']
                point = row['pose']['position']
                if not path or point != path[-1]:
                    path.append(point)
                if env.episode_over:
                    break
                tick = perf_counter()
                action = int(next(policy) if step == 0 else policy.send(obs))
                policy_s = perf_counter() - tick
                policy_total += policy_s
                tick = perf_counter()
                obs = env.step(action)
                env_s = perf_counter() - tick
                env_total += env_s
                step += 1
    finally:
        policy.close()
    metrics = env.get_metrics()
    values = dict(success=float(metrics['success']), spl=float(metrics['spl']),
                  oracle_success=float(metrics['oracle_success']), distance_to_goal=float(metrics['distance_to_goal']),
                  ndtw=float(normalized_dtw(path, evaluator.gt_by_episode[ep.episode_id]['locations'])))
    raw_valid = all(math.isfinite(v) for v in values.values())
    return dict(episode_id=ep.episode_id, seed=seed, scene=ref['scene'], capture=str(folder.relative_to(OUT)),
                gpu_uuid=os.environ['CUDA_VISIBLE_DEVICES'],
                scored=raw_valid, steps=step, frames=step+1, finished_at=now(),
                metrics={k: v if math.isfinite(v) else None for k,v in values.items()},
                streamvln_historical=dict(success=ref['streamvln_success'], spl=ref['streamvln_spl']),
                timing=dict(episode_wall_s=perf_counter()-start, policy_s=policy_total,
                            observation_record_s=record_total, environment_action_s=env_total))


def report(scores, total):
    valid = [r for r in scores.values() if r['scored']]
    def metrics(key):
        return dict(successes=sum(int(r[key]['success']) for r in valid), scored=len(valid),
                    sr=statistics.mean(r[key]['success'] for r in valid) if valid else None,
                    mean_spl=statistics.mean(r[key]['spl'] for r in valid) if valid else None)
    times = [r['timing']['episode_wall_s'] for r in scores.values()]
    save(OUT/'summary.json', dict(updated_at=now(), requested=total, completed=len(scores), scored=len(valid),
        technical=len(scores)-len(valid), streamvln=metrics('metrics'), historical=metrics('streamvln_historical'),
        episode_wall_sum_s=sum(times), episode_wall_mean_s=statistics.mean(times) if times else None,
        episode_wall_median_s=statistics.median(times) if times else None))


def run(gpu):
    import torch
    from core.rxr_handoff import load_policy
    (OUT/'scores').mkdir(exist_ok=True)
    plan = json.loads(PLAN.read_bytes())
    ids = {r['episode_id'] for r in plan['episodes']}
    assert len(ids) == len(plan['episodes']) == plan['count'] == 300 and plan['seed'] == 100
    scores = {p.stem: json.loads(p.read_bytes()) for p in (OUT/'scores').glob('*.json')}
    assert set(scores) <= ids
    report(scores, len(ids))
    status = dict(phase='loading_model', pid=os.getpid(), gpu=gpu, started_at=now(),
                  manifest_sha256=hashlib.sha256(PLAN.read_bytes()).hexdigest())
    save(OUT/'batch.json',status)
    start = perf_counter()
    try:
        evaluator = load_policy(0, plan['seed'])
        status.update(phase='initializing_habitat', model_ready_at=now(), model_startup_s=perf_counter()-start)
        save(OUT/'batch.json',status)
        env, episodes = make_environment(evaluator, plan)
        try:
            intrinsic = evaluator.get_intrinsic_matrix(evaluator.sim_sensors_config.rgb_sensor)
            status.update(phase='navigating', habitat_ready_at=now())
            save(OUT/'batch.json',status)
            with torch.inference_mode():
                replay_id = os.environ.get('VLN_TIMING_REPLAY_EPISODE')
                if replay_id:
                    if replay_id not in scores:
                        raise ValueError('Timing comparison requires an original score for ' + replay_id)
                    folder = OUT/'gpu_timing'/f"gpu_{gpu['index']}"/replay_id
                    if not (folder/'result.json').exists():
                        i = next(i for i, ep in enumerate(episodes) if ep.episode_id == replay_id)
                        result = episode(evaluator, env, episodes[i], plan['episodes'][i], i+1,
                                         intrinsic, plan['seed'], output=folder)
                        save(folder/'result.json', result)
                for i, (ep, ref) in enumerate(zip(episodes,plan['episodes']),1):
                    if ep.episode_id in scores:
                        continue
                    result = episode(evaluator,env,ep,ref,i,intrinsic,plan['seed'])
                    save(OUT/result['capture']/'result.json', result)
                    save(OUT/'scores'/f'{ep.episode_id}.json', result)
                    scores[ep.episode_id] = result
                    report(scores,len(ids))
        finally:
            env.close()
        status['phase']='completed'
        save(OUT/'active.json', dict(phase='completed', at=now()))
    except BaseException as exc:
        status.update(phase='interrupted', error=repr(exc))
        raise
    finally:
        status.update(finished_at=now(), batch_wall_s=perf_counter()-start)
        save(OUT/'batch.json',status)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--gpu',type=int)
    args=parser.parse_args()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    with (OUT/'batch.lock').open('a') as batch_lock:
        fcntl.flock(batch_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        lock, gpu = select_gpu(args.gpu)
        with lock:
            setup_environment(gpu)
            run(gpu)
