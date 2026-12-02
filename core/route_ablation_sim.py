"""Run scene-grouped replay recovery on an explicitly retained Isaac process."""
import copy
import json
import math
import os
from pathlib import Path
import runpy
import subprocess
import time
import traceback

from core.codex_client import CodexSession, now, save
from core.codex_live_takeover import clean_child_env
from core.codex_serial_config import DEFAULTS
from core.codex_serial_guard import RecoveryWatchdog

ROOT = Path(__file__).resolve().parents[1]
PLACE = ROOT/'experiments/inverse_rollback/pose_hold/run_20261126_03_f57/switch_scene.py'
OLD_SCORE = ROOT/'experiments/inverse_rollback/codex_tools_v001/run_20261126_08_five_goal120/score.py'
PROMPT = ROOT/'experiments/inverse_rollback/codex_tools_v001/run_20261126_09_four_goal180/prompt.txt'
CONFIGS = {}


def task_config(job):
    from vlnverse.configs.evaluator.default_config import get_config
    from vlnverse.evaluator.utils.eval import generate_episode
    from vlnverse.projects.dataloader.base import BasePathKeyDataloader
    if job['episode'] not in CONFIGS:
        cfg=get_config(runpy.run_path(str(ROOT/job['config']))['eval_cfg'])
        settings=cfg.dataset.dataset_settings
        loader=BasePathKeyDataloader(dataset_type=cfg.dataset.dataset_type,**{
            k:settings[k] for k in ('base_data_dir','split_data_types','robot_offset','filter_same_trajectory','filter_stairs')})
        loader.task_name='ablation45'
        key,=[k for k,r in loader.path_key_data.items() if r['episode_id']==job['episode']]
        loader.resumed_path_key_list=[key]
        CONFIGS[job['episode']],=generate_episode(loader,cfg)
    return copy.deepcopy(CONFIGS[job['episode']])


def reset_controllers(robot):
    """Clear the actual H1 locomotion history without reloading its weights."""
    import numpy as np
    seen = set()
    def reset(c):
        if id(c) in seen:
            return
        seen.add(id(c))
        for name in ('_old_joint_positions', '_old_policy_obs'):
            if hasattr(c, name):
                setattr(c, name, np.zeros_like(getattr(c, name)))
        for name,value in (('current_steps',0), ('current_action',None),
                           ('applied_joint_positions',None), ('_apply_times_left',0)):
            if hasattr(c, name):
                setattr(c, name, value)
        for sub in (getattr(c, 'sub_controllers', None) or []):
            reset(sub)
    for c in robot.controllers.values():
        reset(c)
    robot.current_action = None


def place(env, job, directory, state):
    import numpy as np
    from omni.physx import get_physx_interface
    from core.step_multiview import state_snapshot
    from internutopia.core.task.metric import create_metric
    from vlnverse.projects.internutopia_vln_extension.tasks.utils import DoneChecker
    from vlnverse.evaluator.utils.common import set_seed
    from core.seeding import episode_seed
    from run_inverse_rollback import save_native_rgb
    task, = env.env.runner.current_tasks.values()
    record = json.loads((ROOT/job['source']).read_text())
    loaded = state.get('scene') == job['scene']
    if not loaded:
        runpy.run_path(str(PLACE))['switch_and_place'](env, previous_episode=task.data['episode_id'],
            destination=directory, source=ROOT/job['source'], episode=job['episode'], scene=job['scene'],
            frame=job['start_frame'], phase=job['phase'], config=ROOT/job['config'])
        task, = env.env.runner.current_tasks.values()
        state.update(scene=job['scene'], scene_loads=state.get('scene_loads',0)+1, task_identity=id(task))
        task._save_rigidbody_statuses()
    else:
        if id(task) != state['task_identity']:
            raise RuntimeError('Retained scene/task identity unexpectedly changed')
        # All cases use the same frozen evaluator configuration; only task data changes.
        next_config=task_config(job)
        if str(next_config.scene_asset_path)!=str(task.config.scene_asset_path):
            raise RuntimeError('Scene grouping disagrees with native scene asset')
        task.config = copy.deepcopy(task.config)
        task.config.data = copy.deepcopy(next_config.data)
        task.data = task.config.data
        task._restore_rigidbody_statuses()
    set_seed(episode_seed(2,job['episode']))
    task.data['reproduction_run_seed'] = 2
    task.data['reproduction_episode_seed'] = episode_seed(2,job['episode'])
    task._done = None
    task.steps = 0
    task.work = True
    task.step_count = record['physical_state_before']['physics_ticks']
    task.done_checker = DoneChecker(task.env_offset, task.robot, task.config)
    task.metrics = {c.name:create_metric(c,task.config) for c in task.config.metrics}
    for metric in task.metrics.values():
        metric.set_up_runtime(task.name, task.env_id, task.env_offset)
    env.env.runner.finished_tasks.discard(task.name)
    reset_controllers(task.robot)
    target = record['physical_state_before']
    art = task.robot.articulation._articulation
    art.set_world_pose(position=np.asarray(target['position']), orientation=np.asarray(target['rotation']))
    art.set_world_velocity(np.zeros(6))
    art.set_joint_positions(np.asarray(target['joints']))
    art.set_joint_velocities(np.asarray(target['joint_velocities']))
    world = env.env.runner._world
    before = int(world.current_time_step_index)
    if world.physics_sim_view is not None:
        world.physics_sim_view.update_articulations_kinematic()
    get_physx_interface().update_transformations(False,True,False,False)
    world.render()
    actual = state_snapshot(task,world)
    errors={}
    for name in ('position','rotation','joints','joint_velocities','camera_position','camera_rotation'):
        a,b=np.asarray(actual[name]),np.asarray(target[name])
        delta=np.max(np.abs(a-b))
        if name in ('rotation','camera_rotation'):
            delta=min(delta,np.max(np.abs(a+b)))
        errors[name]=float(delta)
    verified=max(errors.values())<1e-4 and int(world.current_time_step_index)==before
    if task.data['episode_id'] != job['episode']:
        raise RuntimeError('Task instruction/goal belongs to another episode')
    save(directory/'placement.json',dict(verified=verified,episode_id=job['episode'],scene=job['scene'],
         frame=job['start_frame'],source=job['source'],pid=os.getpid(),state=actual,
         scene_reused=loaded,scene_loads=state['scene_loads'],task_identity=id(task),
         max_abs_errors=errors,placement_ticks=int(world.current_time_step_index)-before,
         controller_history_reset=True,root_velocity_zeroed=True))
    if not verified:
        raise RuntimeError('Restored state differs from registered pose: '+str(errors))
    save_native_rgb(directory/'front.png',task,world,None)
    return task


def recover(env, job, directory):
    # The retained interpreter predates the callback/watchdog bridge interface.
    # Reload this project-local tool module, preserving the loaded Isaac scene.
    import importlib
    serve=importlib.reload(importlib.import_module('vlnverse_robot_bridge')).serve
    review_dir=Path(job['review_directory'])
    review=json.loads((review_dir/'result.json').read_text())
    session=json.loads((review_dir/'codex/session.json').read_text())
    last=review['deviation_reviews'][-1]
    if (session['thread_id']!=last['thread_id'] or session['turns']!=last['turn'] or
        last['answer']['verdict']!='deviated' or review['rollback_target']!=job['rollback_target']):
        raise RuntimeError('Recovery source is not the final deviation turn')
    folder=directory/'recovery'
    folder.mkdir()
    prompt=PROMPT.read_text().replace('{checkpoint}',job['rollback_target']).replace('180',str(job['budget']))
    (folder/'prompt.txt').write_text(prompt)
    config=dict(DEFAULTS,reasoning_effort='medium',movement_budget=job['budget'])
    watch=RecoveryWatchdog(config)
    child=None;reason=None;started=time.monotonic()
    command=['bash',str(ROOT/'scripts/codex_vlnverse_robot.sh'),'exec','--sandbox','read-only',
             '--disable','shell_tool','--disable','unified_exec','--enable','code_mode_host',
             '-c','project_doc_max_bytes=0','-c','model_reasoning_effort="medium"',
             'fork','--model',job.get('model','gpt-6-astra'),'--json','-o',str(folder/'final.txt'),session['thread_id'],prompt]
    with (folder/'events.jsonl').open('x') as events,(folder/'stderr.log').open('x') as errors:
        def launch(endpoint):
            nonlocal child
            environment=clean_child_env()
            environment.update(CODEX_HOME='/mnt/nas/gezuhao/PengTianxiang/.codex',
                VLNVERSE_ROBOT_ENDPOINT=str(endpoint),VLNVERSE_CODEX_MODEL=job.get('model','gpt-6-astra'))
            child=subprocess.Popen(command,cwd=review_dir/'codex',env=environment,stdin=subprocess.DEVNULL,
                                   stdout=events,stderr=errors,start_new_session=True)
            save(folder/'launch.json',dict(pid=child.pid,parent_thread=session['thread_id'],
                 parent_turn=last['turn'],budget=job['budget'],model=environment['VLNVERSE_CODEX_MODEL'],
                 source_review_model=session['config']['model'],command=command,started_at=now()))
        def done(robot):
            nonlocal reason
            if robot.phase=='return_declared':reason='model_declared_complete'
            elif robot.ended:reason='physical_terminal'
            elif robot.phase!='active':raise RuntimeError('Robot tool failed: '+robot.phase)
            elif robot.moves>=job['budget']:reason='movement_budget'
            else:
                watch.check(robot)
                if child.poll() is not None:
                    if child.returncode or not getattr(robot,'completed_calls',0):
                        raise RuntimeError('Recovery client failed without a completed attempt')
                    reason='model_ended_without_declaration'
            return reason is not None
        try:
            robot=serve(env,folder/'live',job['start_frame'],move_limit=job['budget'],on_ready=launch,should_detach=done)
        finally:
            if child is not None:CodexSession._stop(child)
    result=dict(stop_reason=reason,movements=robot.moves,model_declared_success=robot.phase=='return_declared',
                elapsed_seconds=time.monotonic()-started,parent_thread=session['thread_id'],completed_at=now())
    save(folder/'result.json',result)
    return result


def score(job, directory, result):
    original=json.loads((ROOT/job['source']).parents[2].joinpath('complete.json').read_text())['metrics']
    native=json.loads((directory/'native_goal.json').read_text())
    if native['episode_id']!=job['episode'] or native['seed']!=2:
        raise RuntimeError('Score identity mismatch')
    if not math.isclose(native['shortest_path_length'],original['shortest_path_length']):
        raise RuntimeError('Goal metric configuration differs')
    if job['phase']=='terminal':lo=hi=original['TL']
    else:
        path=original['pred_path'];split=job['start_frame']+1
        position=json.loads((ROOT/job['source']).read_text())['observation_position']
        if math.dist(path[split][:2],position[:2])>1e-4:
            raise RuntimeError('Prefix path is not aligned with the restored frame')
        segments=[math.dist(a[:2],b[:2]) for a,b in zip(path,path[1:])]
        lo=sum(segments[:split]);hi=max(lo,original['TL']-sum(segments[split:]))
    shortest=native['shortest_path_length']
    bounds=[float(native['success'])*shortest/max(shortest,p+native['live_TL']) for p in (hi,lo)]
    return dict(case=job['case'],episode_id=job['episode'],seed=2,phase='scored',success=native['success'],
                spl=bounds[0] if bounds[0]==bounds[1] else None,spl_range=bounds,NE=native['NE'],
                baseline=dict(success=bool(original['success']),spl=original['spl']),
                prefix_TL_range=[lo,hi],prefix_measurement='recorded_total_and_frame_bounds',
                recovery=result,reused=False)


def run(env, output):
    output=Path(output)
    state={}
    current,=env.env.runner.current_tasks.values()
    selected=json.loads((output/'manifest.json').read_text())['cases']
    current_scene=current.data['episode_id'].rsplit('_',2)[0]
    matching=[c for c in selected if c['scene']==current_scene]
    if matching:
        state=dict(scene=matching[0]['scene'],scene_loads=0,task_identity=id(current))
        current._save_rigidbody_statuses()
    save(output/'simulator.json',dict(pid=os.getpid(),phase='waiting',started_at=now()))
    try:
        while not (output/'finished.json').exists() and not (output/'halt.json').exists():
            jobs=sorted((output/'jobs').glob('*.json'))
            pending=[p for p in jobs if not p.with_suffix('.done').exists()]
            if not pending:
                time.sleep(.25)
                continue
            path=pending[0];job=json.loads(path.read_text());directory=Path(job['output'])
            save(output/'simulator.json',dict(pid=os.getpid(),phase='placing',case=job['case'],arm=job['arm'],updated_at=now()))
            task=place(env,job,directory,state)
            finish=runpy.run_path(str(OLD_SCORE))['track_goal'](task,job,directory)
            save(output/'simulator.json',dict(pid=os.getpid(),phase='recovering',case=job['case'],arm=job['arm'],
                                             scene=job['scene'],scene_loads=state['scene_loads'],updated_at=now()))
            result=recover(env,job,directory)
            finish()
            save(directory/'score.json',score(job,directory,result))
            path.with_suffix('.done').touch()
            save(output/'simulator.json',dict(pid=os.getpid(),phase='waiting',updated_at=now(),**state))
        save(output/'simulator.json',dict(pid=os.getpid(),phase='retained',finished_at=now(),**state))
    except BaseException:
        save(output/'halt.json',dict(stage='simulation',time=now(),error=traceback.format_exc()))
        raise
