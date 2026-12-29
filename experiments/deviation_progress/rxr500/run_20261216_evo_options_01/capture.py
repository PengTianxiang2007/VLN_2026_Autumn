"""Run native ASENA and StreamVLN on predetermined samples, with front RGB recording."""
import gzip
import importlib.util
import json
import math
import os
import sys
from pathlib import Path
from cohorts import ROOT, OUT, NATIVE, SAMPLE, SEED, now, read, sha, capture_sources


def paths(expert, group, ep):
    return OUT / 'native' / expert / 'scores' / group / (str(ep) + '.json')


def paired_status(plan):
    retained, skipped = [], []
    for ref in plan['paired']:
        key = ref['episode_id']
        files = [paths(expert, 'd', key) for expert in ('asena', 'streamvln')]
        if not all(f.is_file() for f in files):
            break
        if all(read(p)['scored'] for p in files):
            retained.append(key)
        else:
            skipped.append(key)
        if len(retained) == plan['target']:
            break
    return retained, skipped


def stream_worker(api, gpu, folder, plan):
    api.VIEWS = ()
    api.setup_environment(gpu)
    import torch
    from core.rxr_handoff import load_policy
    evaluator = load_policy(0, SEED)
    env, episodes = api.make_environment(evaluator, dict(episodes=plan['paired'], seed=SEED))
    try:
        intrinsic = evaluator.get_intrinsic_matrix(evaluator.sim_sensors_config.rgb_sensor)
        with torch.inference_mode():
            for idx, (ref, ep) in enumerate(zip(plan['paired'], episodes), 1):
                key = ref['episode_id']
                assert ep.episode_id == key
                p = paths('streamvln', 'd', key)
                if not p.exists():
                    raw = api.episode(evaluator, env, ep, dict(ref, streamvln_success=None,
                        streamvln_spl=None), idx, intrinsic, SEED, output=folder)
                    raw.pop('streamvln_historical')
                    assert raw['episode_id'] == key and raw['seed'] == SEED
                    api.save(folder / raw['capture'] / 'result.json', raw)
                    api.save(p, raw)
                print(now(), 'streamvln d recorded', idx, flush=True)
                if idx >= plan['target'] and len(paired_status(plan)[0]) == plan['target']:
                    break
    finally:
        env.close()


def asena_worker(api, gpu, folder, plan):
    from core.paths import model_environment, ensure_data_links, resource_root
    env = model_environment('asenavln', gpu['uuid'])
    os.environ.update(env)
    sys.path[:0] = env['PYTHONPATH'].split(os.pathsep)
    ensure_data_links('asenavln', 'rxr')
    os.chdir(ROOT / 'backbone/asenavln')
    import habitat
    from backbone.asenavln import evaluation as native
    config = native.habitat_config(ROOT / 'backbone/streamvln/config/vln_rxr.yaml')
    assert config.habitat.seed == SEED and config.habitat.environment.max_episode_steps == 200
    source = config.habitat.dataset
    data = habitat.make_dataset(source.type, config=source)
    by_id = {str(e.episode_id): e for e in data.episodes}
    gt = source.data_path.format(split=source.split).replace('.json.gz', '_gt.json.gz')
    with gzip.open(gt, 'rt') as f:
        guide = json.load(f)
    groups = [('a', plan['validation_asena']), ('d', plan['paired'])]
    data.episodes = [by_id[r['episode_id']] for _, refs in groups for r in refs]
    agent = native.NavigationAgent(resource_root() / 'models/asenavln-4b')
    with habitat.Env(config=config, dataset=data) as world:
        for group, refs in groups:
            valid = 0
            for idx, ref in enumerate(refs, 1):
                key = ref['episode_id']
                ep = by_id[key]
                assert (Path(ep.scene_id).stem, str(ep.trajectory_id), ep.info['language']) == (
                    ref['scene'], ref['trajectory_id'], ref['language'])
                p = paths('asena', group, key)
                if not p.exists():
                    locations = guide[key]['locations']
                    cap = native.EpisodeCapture(folder, ref['scene'], ep, locations)
                    result = native.run_episode(world, ep, agent, locations, cap)
                    assert str(result['episode_id']) == key
                    metrics = {k: result[k] for k in ['success','spl','os','ne','ndtw']}
                    ok = all(math.isfinite(x) for x in metrics.values())
                    raw = dict(seed=SEED, episode_id=key, scene=ref['scene'],
                               capture=result['capture'], steps=result['steps'], scored=ok,
                               metrics={k:x if math.isfinite(x) else None for k,x in metrics.items()})
                    api.save(cap.directory / 'result.json', raw)
                    api.save(p, raw)
                valid += int(read(p)['scored'])
                print(now(), 'asena', group, 'recorded', idx, 'valid', valid, flush=True)
                if group == 'd' and idx >= plan['target'] and len(paired_status(plan)[0]) == plan['target']:
                    break
            api.save(folder / (group + '.json'), dict(ended=now(), recorded=idx, valid=valid))


def collect(expert, card):
    plan = read(SAMPLE)
    assert plan['capture_hashes'] == capture_sources() and plan['seed'] == SEED
    assert expert in ('asena', 'streamvln') and card in ('0', '1', '2', '3', '5')
    target = OUT / 'native' / expert
    for group in ('a', 'd'):
        (target / 'scores' / group).mkdir(exist_ok=True, parents=True)
    spec = importlib.util.spec_from_file_location('paired_capture', NATIVE)
    api = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(api)
    api.OUT = target
    lock, gpu = api.select_gpu(int(card))
    with lock:
        start = now()
        api.save(target / ('launch-%d.json' % os.getpid()),
                 dict(start=start, pid=os.getpid(), gpu=gpu, plan=sha(SAMPLE)))
        print(start, 'loading', expert, card, flush=True)
        (stream_worker if expert == 'streamvln' else asena_worker)(api, gpu, target, plan)
        api.save(target / 'complete.json', dict(start=start, end=now(), plan=sha(SAMPLE),
                 recorded=len(list((target/'scores'/'d').glob('*.json')))))
        print(now(), 'finished', expert, flush=True)


if __name__ == '__main__':
    collect(sys.argv[1], sys.argv[2])
