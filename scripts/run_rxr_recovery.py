"""Fork RxR alarm reviews into isolated, native Habitat recovery episodes."""
import collections
import json
import math
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
ARCH = Path('/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn')
HOME_CODEX = Path('/mnt/nas/gezuhao/PengTianxiang/.codex')
REL = Path('inverse_rollback/rxr_codex/run_20261127_01')
OUT, REC = ROOT/'outputs'/REL, ROOT/'experiments'/REL
REV = ROOT/'outputs/deviation_progress/rxr30_v006/run_20261127_04_astra62_10'
ACTIONS = {'forward': 1, 'turn_left': 2, 'turn_right': 3}
CAP = 240


def read(p):
    return json.loads(p.read_bytes())


def save(p, row):
    tmp = p.with_suffix('.tmp')
    tmp.write_text(json.dumps(row, ensure_ascii=False, indent=2, allow_nan=False))
    tmp.replace(p)


def launch():
    manifest = read(REV/'manifest.json')
    groups = collections.defaultdict(list)
    baselines = {str(r['episode_id']): r for r in map(json.loads,(Path(manifest['image_root'])/'result.json').read_text().splitlines())}
    cases = {}
    for eid in manifest['cases']:
        outcome = read(REV/eid/'outcome.json')
        case = cases[eid] = dict(original={k:baselines[eid][k] for k in ('success','spl')}, **outcome)
        if not outcome['rollback_target']:
            continue
        dataset = Path(manifest['dataset'])/(eid+'.json')
        d = read(dataset)
        frame = d['frames'][outcome['alarm_available_frame']]
        session = read(REV/eid/'review/codex/session.json')
        parent = session['thread_id']
        rollout, = (HOME_CODEX/'sessions/2026/11/27').glob('*'+parent+'.jsonl')
        turns = [e['payload']['turn_id'] for e in map(json.loads,rollout.open()) if e['type']=='event_msg' and e['payload']['type']=='task_complete']
        last = read(REV/eid/'review/result.json')['deviation_reviews'][-1]
        assert (parent,len(turns)) == (last['thread_id'],last['turn'])
        case.update(scene=d['scene'],pose=frame['pose'],image=str(Path(manifest['image_root'])/frame['path']),
                    parent=parent,last_turn=turns[-1],rollout=str(rollout))
        groups[d['scene']].append(eid)
    lanes=[[],[]]
    for ids in sorted(groups.values(),key=len,reverse=True):
        min(lanes,key=len).extend(ids)
    OUT.mkdir(parents=True,exist_ok=False)
    save(OUT/'manifest.json',dict(cases=cases,lanes=lanes,seed=100,cap=CAP,git=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()))
    for f in (Path(__file__),ROOT/'scripts/vlnverse_robot_mcp.py',REC/'prompt.txt'):
        shutil.copy2(f,OUT/f.name)
    shutil.copy2(OUT/'manifest.json',REC/'manifest.json')
    sys.path.insert(0,str(ARCH))
    from core.paths import model_environment,model_python
    workers={}
    for gpu,ids in enumerate(lanes):
        env=model_environment('streamvln')
        env.pop('CUDA_VISIBLE_DEVICES',None)
        env.update(CUDA_DEVICE_ORDER='PCI_BUS_ID',MAGNUM_LOG='quiet',HABITAT_SIM_LOG='quiet')
        with (OUT/f'gpu{gpu}.log').open('xb') as log:
            proc=subprocess.Popen([str(model_python('streamvln')),'-Bu',__file__,'worker',str(gpu)],cwd=ARCH/'backbone/streamvln',env=env,
                stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        workers[gpu]=proc.pid
    save(OUT/'workers.json',workers)
    print(lanes,workers)


def controller(case, folder, *, resume=None, turn=0):
    ep = folder/'endpoint.json'
    settings = '{command='+json.dumps(str(ARCH/'.runtime/crossing_vllm27/bin/python'))+',args='+json.dumps(['-B',str(ROOT/'scripts/vlnverse_robot_mcp.py'),'--endpoint',str(ep)])+',startup_timeout_sec=120,tool_timeout_sec=150}'
    local_qwen = case.get('model') == 'route53-qwen27b'
    fresh = 'history_images' in case
    if local_qwen or fresh:
        settings = settings[:-1] + ',required=true}'
    cmd=['/mnt/nas/gezuhao/PengTianxiang/codex-bin/codex','exec','--ignore-user-config','--sandbox','read-only','--skip-git-repo-check',
         '-m',case.get('model','gpt-6.2-astra'),'-c','approval_policy="never"','-c','model_reasoning_effort='+json.dumps(case.get('effort','medium')),'-c','project_doc_max_bytes=0',
         '-c','mcp_servers.rxr='+settings,'-c','web_search="disabled"']
    for feature in ('shell_tool','unified_exec','apps','plugins','hooks','multi_agent','image_generation','view_image'):
        cmd.extend(['--disable',feature])
    prompt=case.get('recovery_prompt')
    if prompt is None:
        prompt=(REC/'prompt.txt').read_text().format(checkpoint=case['rollback_target'])
    if local_qwen:
        prompt += ("\nBegin with a real call to the rxr observe tool to obtain the current camera frame. "
                   "Use the rxr step tool to act on your observations.")
    if case.get('output_schema'):
        cmd+=['--output-schema',str(case['output_schema'])]
    suffix = f'.{turn}' if turn else ''
    if fresh:
        cmd.insert(1, '--no-daemon')
        cmd += ['--disable','mcp_lazy_stdio_startup', '--disable' if local_qwen or case.get('model') == 'deepseek-flash' else '--enable', 'code_mode_host','--json','-o',str(folder/f'final{suffix}.txt')]
        if resume:
            cmd += ['resume',resume,
                    case.get('continuation_prompt', 'Continue the live recovery. If your last response described a next action, call the robot tool to execute it now.')]
        else:
            for image in case['history_images']:
                cmd += ['--image', image]
            cmd += ['--', '-']
    else:
        cmd+=['fork','--json','-o',str(folder/'final.txt'),case['parent'],prompt]
    env=os.environ.copy()
    env.pop('JEV_API_KEY',None)
    for k in ('HTTP_PROXY','HTTPS_PROXY','ALL_PROXY'):
        env[k]=env[k.lower()]='http://127.0.0.1:7892'
    env.update(CODEX_HOME=str(HOME_CODEX),NO_PROXY='127.0.0.1,localhost',no_proxy='127.0.0.1,localhost')
    if local_qwen:
        if not fresh:
            cmd.insert(1,'--no-daemon')
        cmd.remove('--ignore-user-config')
        stage = 'checkpoint_recovery' if case.get('checkpoint_history') is not None else 'recovery'
        cmd[2:2]=['--disable','mcp_lazy_stdio_startup','--disable','code_mode_host','-c',
                  'model_providers.qwen_local.http_headers={X-RxR-Stage='+json.dumps(stage)+'}']
        if case.get('responses_url'):
            cmd[2:2] = ['-c', 'model_providers.qwen_local.base_url='+json.dumps(case['responses_url'])]
        env['CODEX_HOME']=case['codex_home']
        for key in list(env):
            if key.lower() in ('http_proxy','https_proxy','all_proxy') or key in ('OPENAI_API_KEY','OPENAI_BASE_URL','CODEX_API_KEY'):
                env.pop(key)
    if case.get('model') == 'deepseek-flash':
        if not fresh:
            cmd.insert(1,'--no-daemon')
        cmd.remove('--ignore-user-config')
        env.update(CODEX_HOME='/mnt/nas/gezuhao/PengTianxiang/codex-deepseek/home',NO_PROXY='*',no_proxy='*')
        for k in list(env):
            if k.lower() in ('http_proxy','https_proxy','all_proxy'):
                env.pop(k)
    with (folder/f'events{suffix}.jsonl').open('xb') as events,(folder/f'codex{suffix}.log').open('xb') as log:
        if fresh and not resume:
            with (folder/'prompt.txt').open('rb') as prompt_input:
                return subprocess.Popen(cmd,cwd=ROOT,env=env,stdin=prompt_input,stdout=events,stderr=log,start_new_session=True)
        return subprocess.Popen(cmd,cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=events,stderr=log,start_new_session=True)


def run_case(env, episode, case, folder):
    import numpy as np
    from PIL import Image
    def pose():
        return current_pose(env)
    env.current_episode=episode
    obs=env.reset()
    frame=case['alarm_available_frame']
    trace=list(map(json.loads,(Path(case['image']).parent/'trace.jsonl').read_text().splitlines()))
    for row in trace[1:frame+1]:
        if row['action_id']!=0:
            obs=env.step(row['action_id'])
        elif row['step']!=frame:
            raise RuntimeError('Unexpected historical STOP inside prefix')
    wanted=case['pose']
    if math.dist(wanted['xyz'],pose()['xyz'])>0.01:
        raise RuntimeError('Native prefix does not reproduce recorded location')
    env.sim.set_agent_state(wanted['xyz'],wanted['quaternion_xyzw'])
    rgb=env.sim.get_sensor_observations()['rgb'][:,:,:3]
    before=pose()
    image_mae=float(np.abs(rgb.astype(float)-np.asarray(Image.open(case['image']).convert('RGB'))).mean())
    if math.dist(before['xyz'],wanted['xyz'])>.001 or abs(np.dot(before['quaternion_xyzw'],wanted['quaternion_xyzw']))<.99999 or image_mae>5:
        raise RuntimeError(f'Alarm placement or image mismatch: {image_mae}')
    save(folder/'placement.json',dict(frame=frame,verified=True,pose=before,image_mean_absolute_difference=image_mae))
    return drive_live(env,case,folder,rgb)


def current_pose(env):
    from habitat_sim.utils.common import quat_to_coeffs
    state=env.sim.get_agent_state()
    return dict(xyz=state.position.tolist(),quaternion_xyzw=quat_to_coeffs(state.rotation).tolist())


def history_reply(request, checkpoints, capture, handoff_frame, live_images):
    if request['method'] == 'read_checkpoints':
        return {'result': checkpoints}
    frame_id = request.get('frame_id')
    if type(frame_id) is not int or frame_id < 0:
        return {'error': 'Provide a nonnegative integer frame_id.'}
    if frame_id < handoff_frame:
        image = capture / f'{frame_id:04d}.png'
    else:
        image = live_images.get(frame_id)
    if image is None or not image.is_file():
        return {'error': 'This frame is not available on your observed trajectory.'}
    return {'result': {'frame_id': frame_id}, 'image_path': str(image)}


def drive_live(env, case, folder, rgb, after_step=None):
    """Drive the existing Habitat episode from its current action boundary."""
    from PIL import Image
    frame=case['alarm_available_frame']
    def pose():
        return current_pose(env)
    (folder/'frames').mkdir()
    Image.fromarray(rgb).save(folder/'frames/00000.png')
    eid=case['episode_id']
    cap=case.get("movement_budget",CAP)
    handoff=case.get("branch_handoff",False)
    checkpoints = case.get('checkpoint_history')
    report_frame_id = case.get('report_frame_id', checkpoints is not None)
    live_images = {frame: folder/'frames/00000.png'}
    capture = Path(case['image']).parent if checkpoints is not None else None
    moves=seq=0
    declared=False
    cached={}
    with tempfile.TemporaryDirectory(prefix='rxr-live-') as tmp,socket.socket(socket.AF_UNIX) as server:
        sock=str(Path(tmp)/'sim.sock')
        server.bind(sock);server.listen(8);server.settimeout(.5)
        endpoint = dict(socket=sock,status='ready',episode_id=eid,start_frame=frame)
        if checkpoints is not None:
            endpoint['task'] = 'checkpoint_recovery'
        save(folder/'endpoint.json', endpoint)
        proc=controller(case,folder)
        try:
            last_activity=time.monotonic()
            turn = no_progress = turn_start = 0
            while True:
                if proc.poll() is not None:
                    if 'history_images' not in case or proc.returncode or declared or moves >= cap:
                        break
                    suffix = f'.{turn}' if turn else ''
                    final = folder/f'final{suffix}.txt'
                    if seq and final.exists() and final.read_text().strip().startswith('UNABLE_TO_CONTINUE:'):
                        break
                    no_progress = no_progress + 1 if moves == turn_start else 0
                    if no_progress >= 3:
                        raise RuntimeError('Recovery ended repeatedly without executing a movement')
                    with (folder/'events.jsonl').open() as log:
                        session_id = next(e['thread_id'] for e in map(json.loads,log) if e['type']=='thread.started')
                    turn += 1
                    turn_start = moves
                    proc = controller(case, folder, resume=session_id, turn=turn)
                if time.monotonic()-last_activity>600:
                    if declared or moves==cap: break
                    raise TimeoutError('No robot tool call for ten minutes')
                try: conn,_=server.accept()
                except socket.timeout: continue
                with conn:
                    conn.settimeout(30)
                    req=json.loads(conn.makefile('rb').readline(65536))
                    key=req['id']
                    if key in cached: reply=cached[key]
                    else:
                        action=req.get('action');method=req.get('method')
                        if checkpoints is not None and method in ('get_past_frame', 'read_checkpoints'):
                            reply = history_reply(req, checkpoints, capture, frame, live_images)
                            with (folder/'history_reads.jsonl').open('a') as log:
                                log.write(json.dumps(dict(method=method, frame_id=req.get('frame_id'),
                                                          at_frame=frame+moves, ok='error' not in reply))+'\n')
                        elif declared or (moves>=cap and action in ACTIONS) or (report_frame_id and env.episode_over and action is not None):
                            reply={'error':'Movement closed. Report the outcome now.'}
                        elif (method=='observe' and action is None) or (method=='step' and action in (*ACTIONS,'finish_return')):
                            before=pose()
                            if action in ACTIONS:
                                obs=env.step(ACTIONS[action]);moves+=1
                            elif action=='finish_return':
                                declared=True
                                if not handoff:
                                    obs=env.step(0)
                            if action is not None and not (handoff and declared):
                                rgb=obs['rgb'][:,:,:3]
                                if after_step is not None:
                                    after_step(0 if declared else ACTIONS[action],obs)
                            seq+=1
                            Image.fromarray(rgb).save(folder/'frames'/f'{seq:05d}.png')
                            result=dict(sequence=seq,movements=moves,remaining=cap-moves,status='finished' if declared else 'ready')
                            if report_frame_id:
                                result['frame_id'] = frame + moves
                                if checkpoints is not None and action in ACTIONS:
                                    live_images[frame + moves] = folder/'frames'/f'{seq:05d}.png'
                                if (moves == cap or env.episode_over) and not declared:
                                    result['status'] = 'budget_exhausted'
                            reply=dict(result=result)
                            with (folder/'calls.jsonl').open('a') as f:
                                f.write(json.dumps(dict(request=key,method=method,action=action,before=before,after=pose(),result=result,time=time.time()))+'\n')
                        else: reply={'error':'Unsupported action'}
                        cached[key]=reply
                    last_activity=time.monotonic()
                    try:conn.sendall(json.dumps(reply).encode()+b'\n')
                    except BrokenPipeError:pass
                    if moves==cap and 'error' in reply:break
            if proc.poll() not in (0,None) or not seq:
                raise RuntimeError(f'Codex fork exited {proc.poll()}, {seq} receipts')
            with (folder/'events.jsonl').open() as events:
                branch=next(e['thread_id'] for e in map(json.loads,events) if e['type']=='thread.started')
            assert branch!=case['parent']
            m=env.get_metrics()
            save(folder/'result.json',dict(episode_id=eid,branch=branch,parent=case['parent'],moves=moves,declared=declared,
                 stop_reason='finish_return' if declared else 'budget' if moves==cap else 'model_ended',
                 success=float(m['success']),spl=float(m['spl']),distance=float(m['distance_to_goal']),original=case['original']))
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGTERM)
                try:proc.wait(10)
                except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
            save(folder/'endpoint.json',dict(status='closed',episode_id=eid))


def worker(gpu):
    import habitat
    import rxr_dataset
    from habitat_extensions import measures
    from habitat_baselines.config.default import get_config
    manifest=read(OUT/'manifest.json')
    ids=manifest['lanes'][gpu]
    cfg=get_config(str(ARCH/'backbone/streamvln/config/vln_rxr.yaml'))
    with habitat.config.read_write(cfg):
        cfg.habitat.simulator.habitat_sim_v0.gpu_device_id=gpu
    ds=habitat.make_dataset(cfg.habitat.dataset.type,config=cfg.habitat.dataset)
    episodes={e.episode_id:e for e in ds.episodes}
    ds.episodes=[episodes[e] for e in ids]
    with habitat.Env(config=cfg,dataset=ds) as env:
        env.seed(100)
        for eid in ids:
            folder=OUT/eid
            folder.mkdir()
            try:run_case(env,episodes[eid],manifest['cases'][eid],folder)
            except Exception:
                (folder/'error.txt').write_text(traceback.format_exc())
                print(traceback.format_exc(),flush=True)
                if not any(OUT.glob('*/calls.jsonl')):raise
    save(OUT/f'gpu{gpu}_done.json',dict(finished=time.time()))


if __name__=='__main__':
    if sys.argv[1]=='launch':launch()
    else:worker(int(sys.argv[2]))
