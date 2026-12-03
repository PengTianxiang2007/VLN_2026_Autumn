"""Run the mixed-200 R007 handoff pilot in the native RxR habitat."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import run_rxr_recovery as robot
from scripts.run_rxr30_ablation import create_env

RUN = Path('recovery_ablation/rxr_mixed200/run_20261201_r007_01')
REC = ROOT/'experiments'/RUN
SOURCE = ROOT/'outputs/deviation_progress/rxr30_v006/run_20261201_mixed200_action_rules_pair_01'
CASE = 'R007'
MOVEMENT_BUDGET = 300


def stamp():
    return datetime.now(timezone.utc).isoformat()


def run_worker(folder, gpu):
    plan = robot.read(folder/'plan.json')
    if 'cpu_pair' in plan:
        cpus = sorted(os.sched_getaffinity(0))
        offset = plan['cpu_pair'] * 2
        os.sched_setaffinity(0, {cpus[offset % len(cpus)], cpus[(offset+1) % len(cpus)]})
        os.environ.update(OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1',
                          RAYON_NUM_THREADS='1', TOKIO_WORKER_THREADS='2', TOKENIZERS_PARALLELISM='false')
    task = plan['task']
    eid = task['episode_id']
    capture = Path(task['capture'])
    rows = [json.loads(line) for line in (capture/'trace.jsonl').read_text().splitlines()]
    ck = robot.read(folder/'checkpoings.json') if plan.get('arm', 'full') == 'full' else None
    frame = plan['handoff_frame'] if 'handoff_frame' in plan else ck['alarm']['available_at']
    assert rows[frame]['step'] == frame
    if ck is not None:
        assert ck['case'] == task['case'] and ck['episode_id'] == eid and ck['alarm']['available_at'] == frame
        assert all(c['frame'] <= c['available_at'] <= frame for c in ck['checkpoints'])
    prefix_steps = sum(row['action_id'] != 0 for row in rows[1:frame+1])
    budget = plan['movement_budget']
    # Native Habitat also counts the final STOP. Prefix actions still contribute to SPL.
    env, episodes = create_env({'episodes': {eid: task}}, eid, gpu,
                               episode_step_limit=prefix_steps + budget + 1)
    try:
        case = dict(episode_id=eid, alarm_available_frame=frame, pose=rows[frame]['pose'],
                    image=str(capture/rows[frame]['rgb']), parent=None, history_images=[],
                    checkpoint_history=ck, report_frame_id=True, model=plan['model'], effort=plan['effort'],
                    recovery_prompt=(folder/'prompt.txt').read_text(), movement_budget=budget,
                    original=dict(success=task['baseline_success'], spl=task['baseline_spl']))
        if plan['model'] == 'route53-qwen27b':
            case['codex_home'] = plan['codex_home']
            case['responses_url'] = os.environ['RXR_LOCAL_RESPONSES_URL']
        robot.run_case(env, episodes[eid], case, folder)
    finally:
        env.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gpu', type=int, required=True)
    parser.add_argument('--attempt', type=int, default=1)
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    folder = ROOT/'outputs'/RUN/f'attempt_{args.attempt:02d}'/CASE
    if args.worker:
        run_worker(folder, args.gpu)
        return
    folder.mkdir(parents=True, exist_ok=False)
    robot.save(folder/'status.json', dict(phase='starting', utc=stamp(), pid=os.getpid()))
    try:
        source_plan = robot.read(SOURCE/'plan.json')
        task = next(t for t in source_plan['tasks'] if t['case'] == CASE)
        ck = robot.read(SOURCE/'no_rules'/CASE/'checkpoings.json')
        robot.save(folder/'checkpoings.json', ck)
        instruction = robot.read(SOURCE/'no_rules'/CASE/'instruction.json')
        (folder/'prompt.txt').write_text((REC/'prompt.txt').read_text().format(
            original_instruction=instruction, handoff_frame=ck['alarm']['available_at'], movement_budget=MOVEMENT_BUDGET))
        snapshot = folder/'source'
        snapshot.mkdir()
        hashes = {}
        for path in (Path(__file__), Path(robot.__file__), ROOT/'scripts/vlnverse_robot_mcp.py',
                     ROOT/'scripts/run_rxr30_ablation.py', REC/'prompt.txt', robot.ARCH/'backbone/streamvln/config/vln_rxr.yaml'):
            dest = snapshot / path.name
            shutil.copyfile(path, dest)
            hashes[str(path)] = hashlib.sha256(dest.read_bytes()).hexdigest()
        robot.save(folder/'plan.json', dict(task=task, seed=source_plan['habitat_seed'],
                   gpu=args.gpu, movement_budget=MOVEMENT_BUDGET, model='gpt-6.2-astra', effort='xhigh', proxy='http://127.0.0.1:7892',
                   codex_home=str(robot.HOME_CODEX), source=str(SOURCE), source_hashes=hashes,
                   git_head=subprocess.check_output(['git','rev-parse','HEAD'], cwd=ROOT,text=True).strip()))
        paths = runpy.run_path(str(robot.ARCH/'core/paths.py'))
        env = paths['model_environment']('streamvln')
        env.pop('CUDA_VISIBLE_DEVICES', None)
        env['CUDA_DEVICE_ORDER'] = 'PCI_BUS_ID'
        command = [str(paths['model_python']('streamvln')), '-Bu', __file__, '--worker',
                   '--gpu', str(args.gpu), '--attempt', str(args.attempt)]
        with (folder/'worker.log').open('xb') as log:
            with subprocess.Popen(command, cwd=robot.ARCH/'backbone/streamvln', env=env,
                                  stdout=log, stderr=subprocess.STDOUT) as proc:
                robot.save(folder/'status.json', dict(phase='running', utc=stamp(), worker=proc.pid))
                if proc.wait():
                    raise RuntimeError('Habitat/Codex worker failed. See worker.log')
        score = robot.read(folder/'result.json')
        robot.save(folder/'status.json', dict(phase='completed', utc=stamp(), episode_id=score['episode_id']))
    except BaseException:
        robot.save(folder/'status.json', dict(phase='interrupted', utc=stamp(), error=traceback.format_exc()))
        raise


if __name__ == '__main__':
    main()
