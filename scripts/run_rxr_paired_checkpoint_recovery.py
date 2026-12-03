"""Schedule the 55 matched RxR alarm episodes on GPU 1, five live cases per arm."""
import argparse
from collections import deque
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import signal
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import run_rxr_checkpoint_recovery as pilot

robot = pilot.robot
RUN = Path('recovery_ablation/rxr_mixed200/run_20261201_pair55_gpu1_01')
REC = ROOT/'experiments'/RUN
OUT = ROOT/'outputs'/RUN
ARMS = ('full', 'live_only')
GPU = 1
SLOTS = 5
BUDGET = 300


def prepare():
    sources = robot.read(pilot.SOURCE/'plan.json')
    results = robot.read(pilot.SOURCE/'no_rules/summary.json')['cases']
    tasks = [t for t in sources['tasks'] if results[t['case']]['deviated']]
    assert len(tasks) == len({t['episode_id'] for t in tasks}) == 55
    assert sources['habitat_seed'] == 100
    OUT.mkdir(parents=True, exist_ok=False)
    files = [Path(__file__), Path(pilot.__file__), Path(robot.__file__),
             ROOT/'scripts/run_rxr30_ablation.py', ROOT/'scripts/vlnverse_robot_mcp.py',
             ROOT/'core/codex_client.py', REC/'live_only.txt', pilot.REC/'prompt.txt']
    hashes = {}
    for src in files:
        rel = src.relative_to(ROOT)
        dest = OUT/'source'/rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        hashes[str(rel)] = hashlib.sha256(dest.read_bytes()).hexdigest()
    for package in ('scripts', 'core'):
        (OUT/'source'/package/'__init__.py').touch()
    templates = dict(full=(pilot.REC/'prompt.txt').read_text(), live_only=(REC/'live_only.txt').read_text())
    assert not any(word in templates['live_only'].lower() for word in ('checkpoint','json','past_frame','history','historical'))
    cases = []
    for task in tasks:
        case = task['case']
        source = pilot.SOURCE/'no_rules'/case
        ck = robot.read(source/'checkpoings.json')
        instruction = robot.read(source/'instruction.json')
        result = results[case]
        assert result['status'] == 'completed' and ck['case'] == case
        assert result['episode_id'] == ck['episode_id'] == task['episode_id']
        assert (ck['alarm']['A'], ck['alarm']['B']) == (result['alarm_A'], result['alarm_B'])
        frame = ck['alarm']['available_at']
        for arm in ARMS:
            folder = OUT/arm/case
            folder.mkdir(parents=True)
            plan = dict(task=task, arm=arm, handoff_frame=frame, movement_budget=BUDGET,
                        seed=100, model='gpt-6.2-astra', effort='xhigh', gpu=GPU)
            robot.save(folder/'plan.json', plan)
            (folder/'prompt.txt').write_text(templates[arm].format(original_instruction=instruction,
                handoff_frame=frame, movement_budget=BUDGET))
            if arm == 'full':
                shutil.copyfile(source/'checkpoings.json', folder/'checkpoings.json')
        cases.append(dict(case=case, episode_id=task['episode_id'], handoff_frame=frame))
    robot.save(OUT/'manifest.json', dict(cases=cases, arms=ARMS, slots_per_arm=SLOTS, gpu=GPU,
               budget=BUDGET, seed=100, model='gpt-6.2-astra', effort='xhigh', proxy='127.0.0.1:7892',
               code_sha256=hashes, git_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
               experiment=str(REC), original_scoring_source=sources['scoring_source'], source_run=str(pilot.SOURCE),
               habitat_config_sha256=hashlib.sha256((robot.ARCH/'backbone/streamvln/config/vln_rxr.yaml').read_bytes()).hexdigest()))


def metrics(rows):
    n = len(rows)
    successes = sum(int(r['success']) for r in rows)
    return dict(scored=n, successes=successes, sr=successes/n if n else None,
                average_spl=sum(r['spl'] for r in rows)/n if n else None)


def schedule(out, *, slots=None, restore=None, worker_script=__file__):
    manifest = robot.read(out/'manifest.json')
    arms_to_run = manifest['arms']
    slot_count = manifest['slots_per_arm'] if slots is None else slots
    env_setup = runpy.run_path(str(robot.ARCH/'core/paths.py'))
    env = env_setup['model_environment']('streamvln')
    env.pop('CUDA_VISIBLE_DEVICES', None)
    env['CUDA_DEVICE_ORDER'] = 'PCI_BUS_ID'
    py = str(env_setup['model_python']('streamvln'))
    pending = {arm:deque((t['case'],1) for t in manifest['cases']) for arm in arms_to_run}
    scores = {arm:{} for arm in arms_to_run}
    skips = {arm:{} for arm in arms_to_run}
    running = {}
    if restore is not None:
        restore(pending, scores, running)
    def status(phase):
        arms = {}
        for arm in arms_to_run:
            scored = scores[arm]
            arms[arm] = dict(current=metrics(scored.values()), original=metrics([s['original'] for s in scored.values()]),
                             active={c:p.pid for (a,c),(p,_,_) in running.items() if a==arm},
                             queued=len(pending[arm]), technical_skips=skips[arm])
        paired = sorted(set.intersection(*(set(scored) for scored in scores.values())))
        robot.save(out/'status.json', dict(phase=phase, utc=pilot.stamp(), supervisor=os.getpid(), slots_per_arm=slot_count, arms=arms,
                   matched={a:metrics([scores[a][c] for c in paired]) for a in arms_to_run},
                   matched_original=metrics([scores['full'][c]['original'] for c in paired])))
    def stop(signum, stack):
        raise SystemExit(128+signum)
    signal.signal(signal.SIGTERM,stop)
    try:
        while any(pending.values()) or running:
            for (arm, case), (proc, attempt, dest) in list(running.items()):
                returncode = proc.poll()
                if returncode is None:
                    continue
                del running[(arm,case)]
                if returncode==0 and (dest/'result.json').is_file():
                    result=robot.read(dest/'result.json')
                    scores[arm][case]=result
                    robot.save(dest.parent/'score.json',dict(result, attempt=int(dest.name.split('_')[-1])))
                elif attempt < 2:
                    pending[arm].append((case,attempt+1))
                else:
                    skips[arm][case]=str(dest.relative_to(out))
            for arm in arms_to_run:
                occupied = sum(a==arm for a,c in running)
                for _ in range(min(slot_count-occupied,len(pending[arm]))):
                    case, attempt = pending[arm].popleft()
                    base=out/arm/case
                    number = attempt
                    if restore is not None:
                        number = 1 + max((int(d.name.split('_')[-1]) for d in base.glob('attempt_[0-9]*')), default=0)
                    dest=base/f'attempt_{number:02d}'
                    dest.mkdir()
                    for name in ('plan.json','prompt.txt') + (('checkpoings.json',) if arm=='full' else ()):
                        shutil.copyfile(base/name,dest/name)
                    with (dest/'worker.log').open('xb') as log:
                        proc=subprocess.Popen([py,'-Bu',str(worker_script),'worker',str(dest)],env=env,
                            cwd=robot.ARCH/'backbone/streamvln',stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
                    running[(arm,case)]=(proc,attempt,dest)
            status('running' if running else 'completed')
            if running:
                time.sleep(4)
        final=robot.read(out/'status.json')
        lines=['','## 后台队列最终结果','']
        for arm, info in final['arms'].items():
            def show(value):
                n=value['scored']
                return (f"SR {value['successes']}/{n}（{value['sr']:.2%}），平均 SPL {value['average_spl']:.6f}"
                        if n else '暂无，已评分 0 条')
            lines.append(f"- {arm}：{show(info['current'])}。同 ID 和 seed 的原版：{show(info['original'])}。技术跳过 {len(info['technical_skips'])} 条。")
        with (Path(manifest['experiment'])/'README.md').open('a') as f:
            f.write('\n'.join(lines)+'\n')
    except BaseException:
        for proc,_,_ in running.values():
            if proc.poll() is None:
                proc.terminate()
        for proc,_,_ in running.values():
            proc.wait()
        status('interrupted')
        raise


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('launch','supervise','worker'))
    parser.add_argument('path',nargs='?',type=Path)
    args=parser.parse_args()
    if args.command=='launch':
        prepare()
        with (OUT/'supervisor.log').open('xb') as log:
            proc=subprocess.Popen([sys.executable,'-Bu',str(OUT/'source/scripts'/Path(__file__).name),'supervise',str(OUT)],
                         cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        print('Supervisor',proc.pid,'output',OUT,flush=True)
    elif args.command=='supervise':
        schedule(args.path)
    else:
        def terminate(signum, stack):
            raise SystemExit(128+signum)
        signal.signal(signal.SIGTERM,terminate)
        try:
            pilot.run_worker(args.path,GPU)
        except BaseException:
            robot.save(args.path/'technical.json',dict(utc=pilot.stamp(),error=traceback.format_exc()))
            raise

if __name__=='__main__':
    main()
