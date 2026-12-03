"""Recover frozen Qwen Crossing alarms in independent GPT Codex sessions."""
from collections import defaultdict
from datetime import datetime, timezone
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
from scripts import run_rxr_recovery as recovery
from scripts.run_rxr30_ablation import create_env

CATEGORY = Path('recovery_ablation/rxr30')
PILOT = CATEGORY/'run_20261130_05_qwen_alarm_astra3'
NEXT_FIVE = os.environ.get('RXR_ASTRA_NEXT_FIVE') == '1'
RUN = CATEGORY/'run_20261130_06_qwen_alarm_astra5' if NEXT_FIVE else PILOT
REC = ROOT/'experiments'/RUN
OUT = ROOT/'outputs'/RUN
SERIES = Path('deviation_progress/rxr30_v006')
SOURCE = ROOT/'outputs'/SERIES/'run_20261128_qwen_short1_30_02'
BASE = ROOT/'outputs/recovery_ablation/rxr30/run_20261127_01/manifest.json'
read, save = recovery.read, recovery.save


def now():
    return datetime.now(timezone.utc).isoformat()


def prepare(eid, row, native, translations):
    d = read(Path(native['dataset'])/(eid+'.json'))
    folder = SOURCE/f"attempt_{row['attempts']}"/eid
    review = read(next(folder.glob('run/cases/*/result.json')))
    dedup_file = next(folder.glob('dedup/cases/*/result.json'))
    dedup = read(dedup_file)
    alarm = row['alarm_available_frame']
    start, end = row['alarm_interval']
    target = row['rollback_target']
    turns = review['reviews']
    last = turns[-1]
    assert row['valid'] and review['episode_id'] == eid and last['answer']['verdict'] == 'deviated'
    assert (last['from_frame'], last['to_frame'], last['available_at_frame']) == (start,end,alarm)
    assert target['frame'] == start
    evidence = defaultdict(list)
    def attach(im, role):
        frame = im['frame']
        assert 0 <= frame <= alarm and d['frames'][frame]['image'] == im['image_id']
        evidence[frame].append(role)
    def english(zh):
        return translations[hashlib.sha256(zh.encode()).hexdigest()[:16]]
    judgments = []
    for turn in turns:
        assert turn['status'] == 'ok' and turn['available_at_frame'] <= alarm
        answer = turn['answer']
        detail = english(answer['semantic_progress']) if answer['semantic_progress'] else ''
        judgments.append(f"{turn['node_id']} F{turn['node_frame']}: {answer['verdict']}. {detail}".strip())
        for im in turn['images']:
            attach(im, f"{turn['node_id']} review ({im['role']})")
    ready = {node['id']:node['ready_at_frame'] for node in dedup['nodes']}
    for decision in dedup['decisions']:
        node = decision['current_id']
        if decision['needs_model'] and ready[node] <= alarm:
            req = read(dedup_file.parent/'requests'/f'{node}.request.json')
            for im in req['images']:
                if not im.get('missing'):
                    attach(im, 'earlier comparison observation')
    frames = sorted(evidence)
    refs = {f:i for i,f in enumerate(frames,1)}
    earlier = [n for n in row['retained'] if n['frame'] < start and n['frame'] in refs]
    history_images = [str(Path(native['image_root'])/d['frames'][f]['path']) for f in frames]
    assert all(Path(im).is_file() for im in history_images)
    labels = [f"Attachment {refs[f]}: F{f} — {', '.join(dict.fromkeys(evidence[f]))}" for f in frames]
    prompt = (REC/'prompt.txt').read_text().format(
        instruction=d['instruction_en'], alarm=alarm, start=start, end=end, target=target['node_id'],
        target_frame=start, target_image=refs[start], progress=english(target['progress']),
        earlier=', '.join(f"{n['id']} F{n['frame']} (attachment {refs[n['frame']]})" for n in reversed(earlier)) or 'None.',
        history='\n'.join(judgments), attachments='\n'.join(labels))
    if any('\u4e00' <= ch <= '\u9fff' for ch in prompt):
        raise ValueError('Non-English handoff text')
    meta = native['episodes'][eid]
    frame = d['frames'][alarm]
    return dict(episode_id=eid,case_number=d['case_number'],scene=d['scene'],end=meta['end'],original=meta['original'],
                model='gpt-6.2-astra',effort='medium',parent=None,alarm_available_frame=alarm,
                suggested_frame=start,interval=[start,end],history_frames=frames,history_images=history_images,
                recovery_prompt=prompt,pose=frame['pose'],image=str(Path(native['image_root'])/frame['path']))


def worker(eid):
    m=read(OUT/'manifest.json')
    case=m['episodes'][eid]
    dest=OUT/eid
    def stop(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)
    env=None
    try:
        env,eps=create_env(m,eid,case['gpu'])
        recovery.run_case(env,eps[eid],case,dest)
    except BaseException:
        save(dest/'technical.json',dict(time=now(),error=traceback.format_exc()))
        raise
    finally:
        if env is not None:
            env.close()


def supervise():
    m=read(OUT/'manifest.json')
    paths=runpy.run_path(str(recovery.ARCH/'core/paths.py'))
    env=paths['model_environment']('streamvln')
    env.pop('CUDA_VISIBLE_DEVICES',None)
    env.update(CUDA_DEVICE_ORDER='PCI_BUS_ID',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2')
    procs={}
    try:
        for eid in m['episodes']:
            with (OUT/eid/'worker.log').open('xb') as log:
                procs[eid]=subprocess.Popen([str(paths['model_python']('streamvln')),'-Bu',__file__,'worker',eid],
                    cwd=recovery.ARCH/'backbone/streamvln',env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
        save(OUT/'workers.json',{eid:p.pid for eid,p in procs.items()})
        while True:
            active=[eid for eid,p in procs.items() if p.poll() is None]
            rows=[read(f) for f in OUT.glob('*/result.json')]
            def metrics(xs):
                n=len(xs)
                return dict(scored=n,success=sum(r['success'] for r in xs),
                            sr=sum(r['success'] for r in xs)/n if n else None,
                            average_spl=sum(r['spl'] for r in xs)/n if n else None)
            errors=[eid for eid,p in procs.items() if p.poll() not in (0,None) or (OUT/eid/'technical.json').exists()]
            save(OUT/'summary.json',dict(time=now(),active=active,technical=errors,current=metrics(rows),
                                          original=metrics([r['original'] for r in rows])))
            if not active:break
            time.sleep(3)
    finally:
        for p in procs.values():
            if p.poll() is None:p.terminate()
        for p in procs.values():p.wait()


def launch():
    native=read(BASE)
    rows=read(SOURCE/'results.json')
    alarms=sorted((read(Path(native['dataset'])/(eid+'.json'))['case_number'],eid)
                  for eid,row in rows.items() if row['valid'] and row['alarm_interval'])
    assert len(alarms)==14
    translations={}
    for f in ['run_20261128_qwen_short1_30_01/exports/valid14_20261128_01','run_20261128_qwen_short1_30_02/exports/paired30_20261129_01']:
        translations.update(read(ROOT/'experiments'/SERIES/f/'progress_en.json'))
    cases={}
    selected = alarms[:3]
    gpus = (0,1,0)
    selection = 'first three Crossing alarms sorted by original case number'
    if NEXT_FIVE:
        previous = read(ROOT/'outputs'/PILOT/'manifest.json')['episodes']
        selected = [entry for entry in alarms if entry[1] not in previous][:5]
        gpus = (1,0,0,1,1)
        selection = 'next five Crossing alarms by original case number, excluding the three pilot IDs'
        assert len(selected) == 5
    for (_,eid),gpu in zip(selected,gpus):
        case=prepare(eid,rows[eid],native,translations)
        cases[eid]=dict(case,gpu=gpu)
    OUT.mkdir(parents=True,exist_ok=False)
    for eid,case in cases.items():
        (OUT/eid).mkdir()
        (OUT/eid/'prompt.txt').write_text(case['recovery_prompt'])
    save(OUT/'manifest.json',dict(time=now(),episodes=cases,source=str(SOURCE),seed=100,cap=240,
        selection=selection,baseline=str(BASE),
        home=str(recovery.HOME_CODEX),proxy='http://127.0.0.1:7892',commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()))
    source=OUT/'source';source.mkdir()
    for f in (Path(__file__),recovery.ROOT/'scripts/run_rxr_recovery.py',ROOT/'scripts/run_rxr30_ablation.py',
              ROOT/'scripts/vlnverse_robot_mcp.py',REC/'prompt.txt'):
        shutil.copyfile(f,source/f.name)
    with (OUT/'supervisor.log').open('xb') as log:
        p=subprocess.Popen([sys.executable,'-Bu',__file__,'supervise'],cwd=ROOT,stdin=subprocess.DEVNULL,
                           stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    save(OUT/'supervisor.json',dict(pid=p.pid,started=now()))
    print(p.pid,[(eid,c['case_number'],c['gpu'],c['alarm_available_frame'],c['suggested_frame'],len(c['history_images'])) for eid,c in cases.items()])


if __name__=='__main__':
    if sys.argv[1]=='launch':launch()
    elif sys.argv[1]=='supervise':supervise()
    elif sys.argv[1]=='worker':worker(sys.argv[2])
