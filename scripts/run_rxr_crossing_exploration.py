"""One-scene visual exploration using the existing RxR Habitat robot and Codex controller."""
import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import runpy
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import run_rxr_recovery as robot

SCENE = 'zsNo4HB9uLZ'
SPAWN = '6858'
GROUP = Path('crossing_exploration/rxr')


def now():
    return datetime.now(timezone.utc).isoformat()


def append(path, row):
    with path.open('a') as stream:
        stream.write(json.dumps(row, ensure_ascii=False) + '\n')


class Survey:
    def __init__(self, env, out, rgb, previous=None, capture_mode='legacy'):
        self.env, self.out = env, out
        self.capture_mode = capture_mode
        targets = out/'capture_targets.json'
        self.targets = robot.read(targets) if targets.is_file() else None
        self.rgb = rgb
        self.sequence = self.moves = 0
        self.views = {}
        self.catalog = {}
        self.finished = False
        if previous is None:
            (out/'frames').mkdir()
            (out/'catalog').mkdir()
            self.save_catalog()
        else:
            for name in ('frames','catalog'):
                shutil.copytree(previous/name,out/name,copy_function=os.link)
            for name in ('trajectory.jsonl','calls.jsonl'):
                shutil.copy2(previous/name,out/name)
            self.catalog = robot.read(out/'catalog/index.json')['checkpoints']
            self.sequence = max(int(f.stem) for f in (out/'frames').glob('*.png'))
            self.moves = last_action(previous)['action_index']

    def save_catalog(self):
        robot.save(self.out/'catalog/index.json', dict(scene=SCENE, checkpoints=self.catalog))

    def image_result(self, image, **metadata):
        self.sequence += 1
        image.save(self.out/'frames'/f'{self.sequence:05d}.png')
        return dict(sequence=self.sequence, movements=self.moves, **metadata)

    def scan(self):
        from PIL import Image, ImageDraw
        from habitat_sim.utils.common import quat_from_angle_axis, quat_to_coeffs
        import numpy as np
        sim = self.env.sim
        state = sim.get_agent_state()
        sheet = Image.new('RGB', (4*256, 2*216))
        draw = ImageDraw.Draw(sheet)
        self.views.clear()
        for i in range(8):
            rotation = state.rotation * quat_from_angle_axis(-i*math.pi/4, np.array([0., 1., 0.]))
            q = quat_to_coeffs(rotation).tolist()
            obs = sim.get_observations_at(state.position, rotation)
            if obs is None:
                raise RuntimeError('Habitat could not render a scan view')
            im = Image.fromarray(obs['rgb'][:, :, :3].copy())
            self.views[i] = (im, q)
            x, y = (i % 4)*256, (i // 4)*216
            sheet.paste(im.resize((256,192)), (x,y))
            draw.text((x+6,y+194), f'V{i}   {45*i} deg clockwise', fill='white')
        return self.image_result(sheet, view_ids=list(self.views))

    def describe(self, req):
        key, branches = str(req['checkpoint']), req['branches']
        if int(key) < 1 or len(branches) < 2 or not all(b.strip() for b in branches) or not req['landmark'].strip():
            raise ValueError('Give a positive checkpoint ID, landmark and distinct exit descriptions')
        point = self.catalog.setdefault(key, dict(observations=[]))
        if any(max([o['branch'], *o.get('visible_branches', [])]) > len(branches)
               for o in point['observations']):
            raise ValueError('Keep branch IDs already used by archived observations')
        point.update(landmark=req['landmark'], branches=branches)
        self.save_catalog()
        return dict(checkpoint=int(key), branches=branches)

    def collect(self, req):
        from PIL import Image
        key, kind, branch = str(req['checkpoint']), req['kind'], req['branch']
        point = self.catalog.get(key)
        if point is None:
            raise ValueError('Describe the checkpoint and its branches before collecting')
        pose = robot.current_pose(self.env)
        details = {}
        if self.capture_mode == 'junction':
            if kind != 'junction':
                raise ValueError('Only single front-camera junction photos are archived in this run')
            numbers = set(range(1, len(point['branches']) + 1))
            visible = req['visible_branches']
            if branch not in numbers or len(set(visible)) < 2 or not set(visible) <= numbers:
                raise ValueError('Give a registered arrival branch and at least two distinct visible branch IDs')
            if not req['note'].strip():
                raise ValueError('Describe the visible entrances in this image')
            for obs in point['observations']:
                old = obs['pose']
                dot = sum(a*b for a,b in zip(old['quaternion_xyzw'], pose['quaternion_xyzw']))
                if math.dist(old['xyz'], pose['xyz']) < .01 and abs(dot) > .99999:
                    raise ValueError('This checkpoint already has this position and heading; reframe before saving')
            ids = [0]
            views = {0: (Image.fromarray(self.rgb), pose['quaternion_xyzw'])}
            details = dict(incoming_branch=branch, visible_branches=sorted(set(visible)))
        else:
            if kind not in ('panorama','approach','offset'):
                raise ValueError('Unknown observation kind')
            if not (1 <= branch <= len(point['branches']) if kind == 'approach' else branch == 0):
                raise ValueError('Use the registered incoming branch number only for approach observations')
            ids = list(dict.fromkeys(req['views']))
            views = self.views or {0: (Image.fromarray(self.rgb), pose['quaternion_xyzw'])}
        if not ids or any(i not in views for i in ids):
            raise ValueError('Scan at the current position first, or choose [0] for the current front view')
        relative = Path('catalog')/f'P{int(key):02d}'/f'{len(point["observations"])+1:04d}_{kind}'
        folder = self.out/relative
        folder.mkdir(parents=True)
        photos = []
        for i in ids:
            im, q = views[i]
            path = relative/f'V{i}.png'
            im.save(self.out/path)
            photos.append(dict(path=str(path), view=i, view_quaternion_xyzw=q))
        point['observations'].append(dict(kind=kind, branch=branch, note=req['note'], pose=pose,
                                          action_index=self.moves, images=photos, **details))
        self.save_catalog()
        result = dict(checkpoint=int(key), kind=kind, saved=len(photos))
        if self.targets:
            result.update(self.arrival_stats(key, branch), photo_goal=self.targets['photos_per_arrival'])
        return result

    def arrival_stats(self, key, branch):
        poses = [o['pose'] for o in self.catalog.get(key, {}).get('observations', [])
                 if o.get('incoming_branch') == branch]
        separation, rotation = 0., 0.
        for i, a in enumerate(poses):
            for b in poses[:i]:
                separation = max(separation, math.dist(a['xyz'][::2], b['xyz'][::2]))
                dot = abs(sum(x*y for x,y in zip(a['quaternion_xyzw'], b['quaternion_xyzw'])))
                rotation = max(rotation, math.degrees(2*math.acos(min(1.,dot))))
        return dict(arrival_photos=len(poses), position_span_m=round(separation, 3),
                    heading_span_deg=round(rotation, 1))

    def handle(self, req):
        from PIL import Image
        method, action = req['method'], req['action']
        if self.finished:
            raise ValueError('Exploration is closed; give your final summary')
        if method == 'describe':
            return self.describe(req)
        if method == 'collect':
            return self.collect(req)
        if method == 'scan':
            return self.scan()
        if method == 'step' and action == 'finish_return':
            self.finished = True
            return dict(status='finished', movements=self.moves)
        moved, blocked = 0, False
        if method in ('step','move') and action in robot.ACTIONS:
            count = req.get('count',1)
            if not 1 <= count <= 8:
                raise ValueError('Use 1–8 native actions')
            self.views.clear()
            for _ in range(count):
                before = robot.current_pose(self.env)
                obs = self.env.sim.step(robot.ACTIONS[action])
                self.rgb = obs['rgb'][:, :, :3].copy()
                after = robot.current_pose(self.env)
                self.moves += 1
                moved += 1
                blocked = action == 'forward' and math.dist(before['xyz'],after['xyz']) < .025
                append(self.out/'trajectory.jsonl', dict(action_index=self.moves, action=action,
                       before=before, after=after, blocked=blocked))
                if blocked:
                    break
        elif method != 'observe':
            raise ValueError('Unsupported robot operation')
        return self.image_result(Image.fromarray(self.rgb), executed=moved, blocked=blocked)

    def coverage_gaps(self):
        gaps = []
        if self.targets:
            for key, count in self.targets['branches_per_checkpoint'].items():
                for branch in range(1, count+1):
                    measured = self.arrival_stats(key, branch)
                    if measured['arrival_photos'] < self.targets['photos_per_arrival']:
                        gaps.append(f"P{int(key):02d}/B{branch}: {measured['arrival_photos']} photos, "
                                    f"target {self.targets['photos_per_arrival']}")
                    elif measured['position_span_m'] < .1 or measured['heading_span_deg'] < 10:
                        gaps.append(f"P{int(key):02d}/B{branch}: limited pose diversity {measured}")
        for key, point in self.catalog.items():
            obs = point['observations']
            if self.capture_mode == 'junction':
                n = len(point['branches'])
                if len(obs) < n:
                    gaps.append(f'P{key}: {len(obs)} distinct junction photos for {n} branches')
                seen = {b for o in obs for b in o['visible_branches']}
                for b in sorted(set(range(1, n+1)) - seen):
                    gaps.append(f'P{key}: B{b} not visible in archived photos')
                continue
            sources = [v['pose']['xyz'] for v in obs if v['kind']=='panorama']
            if not sources:
                gaps.append(f'P{key}: no central panorama')
            offsets = [v['pose']['xyz'] for v in obs if v['kind']=='offset']
            if not any(math.dist(a,b) > .05 for a in sources for b in offsets):
                gaps.append(f'P{key}: no distinct offset position')
            approaches = {v['branch'] for v in obs if v['kind']=='approach'}
            for b in range(1, len(point['branches'])+1):
                if b not in approaches:
                    gaps.append(f'P{key}: missing approach from B{b}')
        return gaps


def last_action(folder):
    with (folder/'trajectory.jsonl').open() as log:
        for line in log:
            last = json.loads(line)
    return last


def drive(survey, folder, manifest):
    config = dict(model='gpt-6.2-astra', effort=manifest['effort'], history_images=[], recovery_prompt=(folder/'prompt.txt').read_text(),
                  continuation_prompt='Continue exploring the same live scene and catalog with the RxR tools. Finish using step(finish_return) when done.')
    if manifest.get('thread_id'):
        config['continuation_prompt'] = ('Continue the same one-scene exploration from your last live position. '
            'The previous pose, catalog, branch IDs and images are restored. Your reasoning effort is now xhigh. '
            'Use a fresh rxr scan to synchronize before moving or collecting. Continue your previous exploration and '
            'complete the capture protocol in the original instructions. Finish with step(finish_return).')
    cache = {}
    receipts = sum(1 for _ in (folder/'calls.jsonl').open()) if (folder/'calls.jsonl').exists() else 0
    turn = idle_turns = 0
    proc = None
    with tempfile.TemporaryDirectory(prefix='rxr-explore-') as tmp, socket.socket(socket.AF_UNIX) as server:
        server.bind(str(Path(tmp)/'robot.sock'))
        server.listen(4)
        server.settimeout(1)
        robot.save(folder/'endpoint.json', dict(socket=server.getsockname(),status='ready',task='crossing_exploration',
                                               capture_mode=survey.capture_mode))
        try:
            proc = robot.controller(config,folder,resume=manifest.get('thread_id'))
            last = time.monotonic()
            turn_receipts = 0
            while True:
                if proc.poll() is not None:
                    if proc.returncode:
                        raise RuntimeError(f'Codex exited with code {proc.returncode}; see codex log')
                    if survey.finished:
                        break
                    idle_turns = idle_turns + 1 if receipts == turn_receipts else 0
                    if idle_turns >= 2:
                        raise RuntimeError('Codex ended twice without robot activity')
                    with (folder/'events.jsonl').open() as log:
                        tid = next(json.loads(line)['thread_id'] for line in log if '"thread.started"' in line)
                    turn += 1
                    turn_receipts = receipts
                    proc = robot.controller(config, folder, resume=tid, turn=turn)
                if time.monotonic() - last > 900:
                    if survey.finished:
                        break
                    raise TimeoutError('No robot request for 15 minutes')
                try:
                    conn, _ = server.accept()
                except socket.timeout:
                    continue
                with conn:
                    conn.settimeout(30)
                    req = json.loads(conn.makefile('rb').readline(65536))
                    key = req['id']
                    if key not in cache:
                        try:
                            reply = dict(result=survey.handle(req))
                        except ValueError as err:
                            reply = dict(error=str(err))
                        cache[key] = reply
                        receipts += 1
                        append(folder/'calls.jsonl', dict(time=now(),request=req,reply=reply))
                        robot.save(folder/'status.json',dict(state='exploring', time=now(), receipts=receipts,
                                   movements=survey.moves, checkpoints=len(survey.catalog),
                                   last_method=req['method'], codex_pid=proc.pid, effort=config['effort']))
                    last = time.monotonic()
                    try:
                        conn.sendall(json.dumps(cache[key]).encode()+b'\n')
                    except BrokenPipeError:
                        pass
        finally:
            if proc is not None and proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                try:
                    proc.wait(10)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL)
                    proc.wait()
            robot.save(folder/'endpoint.json',dict(status='closed'))


def worker(out, rec, gpu):
    # The EGL selector is for this Habitat process only.
    if gpu == -1:
        os.environ.pop('LD_PRELOAD',None)
    from scripts.run_rxr30_ablation import create_env
    def interrupt(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, interrupt)
    env = None
    try:
        env, episodes = create_env({'episodes':{SPAWN:{'end':0}}}, SPAWN, gpu)
        episode = episodes[SPAWN]
        if Path(episode.scene_id).stem != SCENE:
            raise ValueError('RxR start pose belongs to a different scene')
        env.current_episode = episode
        obs = env.reset()
        manifest = robot.read(out/'manifest.json')
        previous = out.parent/manifest['previous_run'] if manifest.get('previous_run') else None
        if previous:
            import numpy as np
            target = last_action(previous)['after']
            env.sim.set_agent_state(target['xyz'],target['quaternion_xyzw'])
            actual = robot.current_pose(env)
            if math.dist(actual['xyz'],target['xyz']) > .001 or abs(np.dot(actual['quaternion_xyzw'],target['quaternion_xyzw'])) < .99999:
                raise RuntimeError('Could not restore the last recorded pose')
            obs = env.sim.get_sensor_observations()
        survey = Survey(env, out, obs['rgb'][:, :, :3].copy(), previous, manifest.get('capture_mode','legacy'))
        robot.save(out/'start.json',dict(scene=SCENE, pose=robot.current_pose(env), seed=100, gpu=gpu, action_index=survey.moves))
        drive(survey,out,manifest)
        gaps = survey.coverage_gaps()
        state = 'finished_with_gaps' if gaps else 'finished'
        summary = dict(state=state, time=now(), checkpoints=len(survey.catalog), movements=survey.moves,
                       images=sum(len(o['images']) for p in survey.catalog.values() for o in p['observations']),
                       missing=gaps, coverage='agent-reported')
    except BaseException:
        summary = dict(state='interrupted',time=now(),error=traceback.format_exc())
        raise
    finally:
        if env is not None:
            env.close()
        robot.save(out/'status.json',summary)
        with (rec/'README.md').open('a') as log:
            log.write('\n结束记录 '+json.dumps(summary,ensure_ascii=False)+'\n')


def launch(out,rec,gpu,effort='medium',previous_run=None,capture_mode=None):
    thread_id = None
    if previous_run:
        previous = out.parent/previous_run
        prior = robot.read(previous/'manifest.json')
        old_mode = prior.get('capture_mode','legacy')
        if capture_mode and capture_mode != old_mode:
            raise ValueError('Use a fresh run when changing capture protocol')
        capture_mode = old_mode
        if prior['scene'] != SCENE or robot.read(previous/'endpoint.json')['status'] != 'closed':
            raise ValueError('Continuing requires a closed previous controller in this scene')
        with (previous/'events.jsonl').open() as log:
            thread_id = next(e['thread_id'] for e in map(json.loads,log) if e['type']=='thread.started')
    out.mkdir(parents=True,exist_ok=False)
    source=out/'source'
    source.mkdir()
    for f in (Path(__file__),ROOT/'scripts/vlnverse_robot_mcp.py', ROOT/'scripts/run_rxr_recovery.py',
              ROOT/'scripts/run_rxr30_ablation.py',rec/'prompt.txt'):
        shutil.copy2(f,source/f.name)
    shutil.copy2(rec/'prompt.txt',out/'prompt.txt')
    target_file = rec/'capture_targets.json'
    if target_file.is_file():
        shutil.copy2(target_file, out/target_file.name)
        shutil.copy2(target_file, source/target_file.name)
    robot.save(out/'manifest.json',dict(scene=SCENE,spawn_episode=SPAWN,seed=100,gpu=gpu,model='gpt-6.2-astra',
        renderer='Mesa llvmpipe (CPU)' if gpu == -1 else 'NVIDIA EGL',
        effort=effort,capture_mode=capture_mode or 'legacy',previous_run=previous_run,thread_id=thread_id,proxy='127.0.0.1:7892',home=str(robot.HOME_CODEX),time=now(),
        commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),source_snapshot='source'))
    paths=runpy.run_path(str(robot.ARCH/'core/paths.py'))
    env=paths['model_environment']('streamvln')
    env.pop('CUDA_VISIBLE_DEVICES',None)
    env.update(CUDA_DEVICE_ORDER='PCI_BUS_ID',MKL_NUM_THREADS='1')
    if gpu == -1:
        selector = source/'mesa_software_device.c'
        shutil.copy2(rec.parent/selector.name,selector)
        library = out/'mesa_software_device.so'
        subprocess.run(['cc','-O2','-fPIC','-shared',str(selector),'-o',str(library),'-ldl'],check=True)
        env.update(LD_PRELOAD=str(library),CUDA_VISIBLE_DEVICES='',GALLIUM_DRIVER='llvmpipe',LP_NUM_THREADS='2',
                   __EGL_VENDOR_LIBRARY_FILENAMES='/usr/share/glvnd/egl_vendor.d/50_mesa.json')
    robot.save(out/'status.json',dict(state='starting',time=now()))
    with (out/'worker.log').open('xb') as log:
        proc=subprocess.Popen([str(paths['model_python']('streamvln')),'-Bu',__file__,'worker',out.name,str(gpu)],
            cwd=robot.ARCH/'backbone/streamvln',env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,
            start_new_session=True)
    robot.save(out/'worker.json',dict(pid=proc.pid, time=now()))
    print(proc.pid, out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode',choices=['launch','worker'])
    parser.add_argument('run')
    parser.add_argument('gpu',type=int)
    parser.add_argument('--effort',choices=['medium','xhigh'],default='medium')
    parser.add_argument('--continue-from')
    parser.add_argument('--capture-mode',choices=['legacy','junction'])
    args=parser.parse_args()
    relative = GROUP/args.run
    out, rec = ROOT/'outputs'/relative, ROOT/'experiments'/relative
    if args.mode == 'launch':
        launch(out,rec,args.gpu,args.effort,args.continue_from,args.capture_mode)
    else:
        worker(out,rec,args.gpu)
