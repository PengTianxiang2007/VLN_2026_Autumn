"""Record the four raw egocentric views and the synchronized robot world pose at every step."""
import base64
import importlib.util
import math
import os
from pathlib import Path
import sys
import tempfile
from time import perf_counter
import requests
from paths import ASSETS, HERE, OUT, now, read, report, save
from navgpt.planner.tools.vla_client import NavGPTVLAClient, pose_unchanged
import json

VIEWS = ('front', 'right', 'back', 'left')

def make_env():
    name='navgpt.environment.r2r_habitat024'
    spec=importlib.util.spec_from_file_location(name,OUT/'r2r_habitat024.py')
    mod=importlib.util.module_from_spec(spec)
    sys.modules[name]=mod
    spec.loader.exec_module(mod)
    return mod.R2RCEEnv(dataset='rxr',split='val_unseen',data_root=str(ASSETS/'rxr'),scene_root=str(ASSETS),
                        episodes_file=str(OUT/'guide300.json.gz'),roles='guide',languages='en-US,en-IN',blind=False,
                        config={'max_steps':400,'rgb_size':512,'pano_size':400,'turn_angle_deg':30,
                                'step_size_m':0.25,'allow_sliding':True,'seed':100})

def capture(env, folder, step):
    pano=env.observe_pano()
    if pano.get('blind',True) or pano.get('step_index')!=step:
        raise RuntimeError(f'Missing real observation for step {step}')
    views=pano['raw_views']
    pose=pano['pose']
    if (len(pose['position'])!=3 or len(pose['rotation_wxyz'])!=4 or
            not all(math.isfinite(float(v)) for v in (*pose['position'],*pose['rotation_wxyz'],pose['heading_rad']))):
        raise ValueError(f'Invalid robot pose at step {step}')
    for view in VIEWS:
        (folder/view/f'{step:04d}.png').write_bytes(base64.b64decode(views[view],validate=True))
    return views,pose

def episode(env, server, idx, ref, output=OUT):
    start=perf_counter()
    eid=ref['episode_id']
    parent=output/'capture'/eid
    parent.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(dir=parent,prefix='attempt_'))
    for view in VIEWS:
        (folder/view).mkdir()
    meta=env.set_episode_by_index(idx)
    if str(meta.get('episode_id'))!=eid or Path(meta['scene_id']).stem!=ref['scene']:
        raise ValueError(f'Episode placement failed or ID differs: {meta}')
    client=NavGPTVLAClient(server)
    # Seed the policy history sampling and clear policy state between episodes.
    reply=requests.post(server+'/reset',json={'seed':100},timeout=90)
    reply.raise_for_status()
    save(folder/'episode.json',dict(**meta,seed=100,started_at=now(),streamvln=ref))
    action_times=observe_times=env_times=0.0
    previous=None
    stuck=False
    term=False
    action=None
    nav_start=perf_counter()
    with (folder/'trace.jsonl').open('x',buffering=1) as trace:
        for step in range(401):
            tick=perf_counter()
            views,pose=capture(env,folder,step)
            frame_s=perf_counter()-tick
            observe_times+=frame_s
            trace.write(json.dumps(dict(step=step,utc=now(),elapsed_s=perf_counter()-start,pose=pose,
                        action=action,terminal=term,observation_record_s=frame_s,images={v:f'{v}/{step:04d}.png' for v in VIEWS}),
                        allow_nan=False)+'\n')
            if term:break
            if step>=400:raise RuntimeError('Environment failed to terminate at the configured horizon')
            tick=perf_counter()
            advice=client.act(views=views,instruction=meta['instruction'],episode_id=eid,
                              position=pose['position'],rotation_wxyz=pose['rotation_wxyz'],is_stuck=stuck)
            request_s=perf_counter()-tick
            action_times+=request_s
            tick=perf_counter()
            if advice['should_stop']:
                result=env.step(0)
                action={'name':'STOP'}
                term=True
            else:
                if advice['position'] is None or advice['rotation_xyzw'] is None:
                    raise ValueError('NavGPT3 returned no target')
                result=env.teleport(advice['position'],advice['rotation_xyzw'],advice['theta'],stuck)
                action=dict(name='TELEPORT',position=advice['position'],rotation_xyzw=advice['rotation_xyzw'],
                            theta=advice['theta'],fallback=result.get('fallback'),navigable=result.get('navigable'))
                term=bool(result.get('terminated') or result.get('truncated'))
                stuck=pose_unchanged(previous,result.get('pose'))
                previous=result.get('pose')
            if 'error' in result:raise RuntimeError(str(result['error']))
            move_s=perf_counter()-tick
            env_times+=move_s
            action.update(policy_request_s=request_s,environment_action_s=move_s)
    m=env.evaluate()
    if int(m['steps_taken'])!=step or m['success'] not in (0,1) or not all(
        isinstance(m.get(k),(int,float)) and math.isfinite(m[k]) for k in ('distance_to_goal','spl','ndtw')):
        raise ValueError(f'Invalid score for {eid}: {m}')
    timing=dict(episode_wall_s=perf_counter()-start,navigation_scoring_wall_s=perf_counter()-nav_start,
                policy_request_s=action_times,observation_record_s=observe_times,environment_action_s=env_times)
    item=dict(episode_id=eid,seed=100,steps=step,frames=step+1,finished_at=now(),capture=str(folder.relative_to(OUT)),
              gpu_uuid=os.environ['CUDA_VISIBLE_DEVICES'],
              metrics=m,streamvln=dict(success=ref['streamvln_success'],spl=ref['streamvln_spl'],
                                      historical_online_wall_s=ref['streamvln_online_wall_s']),timing=timing)
    save(folder/'result.json',item)
    return item

def main(server):
    episodes=read(HERE/'episodes.json')['episodes']
    (OUT/'scores').mkdir(exist_ok=True)
    completed={s['episode_id'] for s in report()}
    env=make_env()
    try:
        replay_id = os.environ.get('VLN_TIMING_REPLAY_EPISODE')
        if replay_id:
            if replay_id not in completed:
                raise ValueError('Timing comparison requires an original score for ' + replay_id)
            gpu = read(OUT/'batch.json')['gpu']
            folder = OUT/'gpu_timing'/f'gpu_{gpu}'/replay_id
            if not (folder/'result.json').exists():
                idx = next(i for i, ref in enumerate(episodes) if ref['episode_id'] == replay_id)
                save(OUT/'active.json', dict(phase='timing_replay', index=idx+1, episode_id=replay_id,
                                             started_at=now(), output=str(folder.relative_to(OUT))))
                item = episode(env, server, idx, episodes[idx], output=folder)
                save(folder/'result.json', item)
        for idx,ref in enumerate(episodes):
            if ref['episode_id'] in completed: continue
            for attempt in (1,2):
                save(OUT/'active.json',dict(phase='navigating',index=idx+1,episode_id=ref['episode_id'],
                                           attempt=attempt,started_at=now()))
                try:
                    item = episode(env,server,idx,ref)
                    save(OUT/'scores'/f"{ref['episode_id']}.json", item)
                    report()
                    break
                except Exception as err:
                    with (OUT/'errors.jsonl').open('a') as f:
                        f.write(json.dumps(dict(at=now(),episode_id=ref['episode_id'],attempt=attempt,error=repr(err)))+'\n')
                    if attempt==2:raise
        assert len(report())==300
        save(OUT/'active.json',dict(phase='completed',at=now()))
    finally:env.close()

if __name__=='__main__':
    main(sys.argv[1])
