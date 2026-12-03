"""Freeze 50 scored online first alarms and submit one independent full recovery per case."""
import hashlib
import json
from pathlib import Path
import random
import shutil
import subprocess
import sys

from scripts import run_rxr_paired_checkpoint_recovery as batch

ROOT = batch.ROOT
HERE = Path(__file__).resolve().parent
OUT = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
SERIES = Path('deviation_progress/rxr30_v006')
RUNS = [f'run_20261201_online_qwen{suffix}_01' for suffix in ('50_timing','100_timing','400')]
SOURCE = ROOT/'outputs'/SERIES
LAST = SOURCE/RUNS[-1]
PREVIOUS = batch.OUT/'full/R007'
SEED = 20261202
read, save = batch.robot.read, batch.robot.save


def alarm_checkpoints(folder, case, eid, alarm, guidance):
    source = folder/'qwen_supervision'
    result = read(source/'result.json')
    assert result['first_alarm'] == alarm
    first = result['retained'][:1]
    ready = {}
    verdicts = {}
    with (source/'events.jsonl').open() as stream:
        for line in stream:
            row = json.loads(line)
            kind, at = row['kind'], row['robot_frame']
            if kind == 'selection' and row['candidate'] in first:
                ready[row['candidate']] = at
            elif kind == 'dedup' and row['answer'] == 'different':
                ready[row['current']] = at
            elif kind == 'verdict':
                verdicts[row['B']] = row
                if row['deviated']:
                    assert (row['A'], row['B'], at) == (alarm['A'],alarm['B'],alarm['robot_frame'])
                    break
        else:
            raise ValueError(f'Missing first verdict for {case}')
    points = []
    for frame, at in sorted(ready.items()):
        assert frame in result['retained'] and frame <= at <= alarm['robot_frame']
        point = dict(frame=frame, available_at=at, review_verdict=None, estimated_completed_instruction=None)
        r = verdicts.get(frame)
        if r is not None:
            if r['deviated']:
                point.update(review_verdict='OFF_ROUTE',prior_progress=dict(frame=r['A'],estimated_completed_instruction=r['progress_at_A']))
            else:
                point.update(review_verdict='ON_ROUTE',estimated_completed_instruction=r['committed_progress'])
        points.append(point)
    return dict(case=case,episode_id=eid,checkpoint_guidance=guidance,
                alarm=dict(A=alarm['A'],B=alarm['B'],available_at=alarm['robot_frame']),checkpoints=points)


def prepare(directory=HERE, slots=50, completed_run=None):
    out = ROOT/'outputs'/directory.relative_to(ROOT/'experiments')
    cohort = read(ROOT/'experiments'/SERIES/RUNS[-1]/'cohort500.json')['episodes']
    scores = read(LAST/'summary500.json')['episodes']
    numbers = {str(t['episode_id']): f'R{i:03d}' for i,t in enumerate(cohort,1)}
    pool = sorted((s for s in scores if s['first_alarm'] is not None and s['success'] is not None),
                  key=lambda s:int(s['episode_id']))
    assert len(pool) == len({s['episode_id'] for s in pool}) == 126 and len(numbers)==500
    if completed_run is None:
        selected = random.Random(SEED).sample(pool,50)
        selection = dict(sampling_seed=SEED,eligible=126,order='Numeric episode ID, random.Random(seed).sample(pool, 50)')
    else:
        previous = read(completed_run/'manifest.json')
        excluded = {row['episode_id'] for row in previous['cases']}
        scored = {read(path)['episode_id'] for path in (completed_run/'full').glob('*/score.json')}
        assert len(excluded) == 50 and excluded == scored
        assert excluded <= {row['episode_id'] for row in pool}
        selected = [row for row in pool if row['episode_id'] not in excluded]
        assert len(selected) == 76
        selection = dict(eligible=126, excluded_run=str(completed_run), excluded_count=len(excluded),
                         order='All remaining eligible episode IDs, in cohort500 case order')
    selected.sort(key=lambda row:numbers[row['episode_id']])
    captures = {}
    for run in RUNS:
        native = SOURCE/run/'online'
        for row in map(json.loads,(native/'result.json').read_text().splitlines()):
            eid = str(row['episode_id'])
            assert eid not in captures
            captures[eid] = (native/row['capture'], row)
    guidance = read(PREVIOUS/'checkpoings.json')['checkpoint_guidance']
    template = (batch.pilot.REC/'prompt.txt').read_text()
    cases, inputs = [], []
    for lane, score in enumerate(selected):
        eid = score['episode_id'];case = numbers[eid]
        folder, native = captures[eid]
        alarm = score['first_alarm'];frame = alarm['robot_frame']
        assert (native['success'], native['spl']) == (score['success'],score['spl'])
        ck = alarm_checkpoints(folder, case, eid, alarm, guidance)
        episode = read(folder/'episode.json')
        assert str(episode['episode_id'])==eid and episode['scene_id']==native['scene_id']
        with (folder/'trace.jsonl').open() as stream:
            trace = next(r for r in map(json.loads,stream) if r['step']==frame)
        assert (folder/trace['rgb']).is_file() and len(trace['pose']['quaternion_xyzw'])==4
        task=dict(case=case,episode_id=eid,scene=native['scene_id'],capture=str(folder),terminal=native['steps'],
                  baseline_success=score['success'],baseline_spl=score['spl'])
        plan=dict(task=task,arm='full',handoff_frame=frame,movement_budget=300,seed=100,
                  model='gpt-6.2-astra',effort='medium',gpu=1,cpu_pair=lane)
        inputs.append((case,plan,ck,template.format(original_instruction=episode['instruction'].strip(),
                                                    handoff_frame=frame,movement_budget=300)))
        cases.append(dict(case=case,episode_id=eid,scene=task['scene'],A=alarm['A'],B=alarm['B'],
                          handoff_frame=frame,baseline_success=score['success'],baseline_spl=score['spl']))
    out.mkdir(parents=True,exist_ok=False)
    for case,plan,ck,prompt in inputs:
        d=out/'full'/case
        d.mkdir(parents=True)
        save(d/'plan.json',plan);save(d/'checkpoings.json',ck);(d/'prompt.txt').write_text(prompt)
    selection['cases'] = cases
    save(directory/'selection.json',selection)
    hashes={}
    files=[Path(__file__),ROOT/'scripts/run_rxr_paired_checkpoint_recovery.py',ROOT/'scripts/run_rxr_checkpoint_recovery.py',
           ROOT/'scripts/run_rxr30_ablation.py',ROOT/'scripts/run_rxr_recovery.py',ROOT/'scripts/vlnverse_robot_mcp.py',
           ROOT/'core/codex_client.py',directory/'selection.json',batch.pilot.REC/'prompt.txt']
    if directory != HERE:
        files.append(directory/'run.py')
    for src in files:
        rel=src.relative_to(ROOT)
        dest=out/'source'/rel
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dest)
        hashes[str(rel)]=hashlib.sha256(dest.read_bytes()).hexdigest()
    for pkg in ('scripts','core'):
        (out/'source'/pkg/'__init__.py').touch()
    save(out/'manifest.json',dict(selection,arms=['full'],slots_per_arm=slots,gpu=1,budget=300,seed=100,
         model='gpt-6.2-astra',effort='medium',experiment=str(directory),source_run=str(LAST),
         source_summary_sha256=hashlib.sha256((LAST/'summary500.json').read_bytes()).hexdigest(),
         codex_home=str(batch.robot.HOME_CODEX),proxy='127.0.0.1:7892',code_sha256=hashes,
         git_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()))


    return out


def launch(directory=HERE, slots=50, completed_run=None):
    out = prepare(directory, slots, completed_run)
    with (out/'supervisor.log').open('xb') as log:
        proc=subprocess.Popen([sys.executable,'-Bu',str(out/'source/scripts/run_rxr_paired_checkpoint_recovery.py'),
            'supervise',str(out)],cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDout,start_new_session=True)
    print('supervisor',proc.pid,out,flush=True)


if __name__=='__main__':
    launch()
