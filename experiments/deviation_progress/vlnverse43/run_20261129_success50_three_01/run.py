"""Run the frozen VLNVerse success cohort through the existing three-policy pipeline."""
import json
import subprocess
import sys
from pathlib import Path

import cv2

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from experiments.deviation_progress.rxr30_v006.run_20261128_success50_three_01 import run as pipeline
from core.codex_client import now, sha256
from scripts.run_deviation_progress_review import save

OUT = ROOT / 'outputs' / HERE.relative_to(ROOT / 'experiments')
SAMPLE = HERE / 'selection.json'


def extract(number, eid, source):
    case = pipeline.read(source)
    steps = [json.loads(line) for line in (source.parent/'steps.jsonl').read_text().splitlines()]
    assert case['episode_id'] == eid and case['metrics']['success'] == 1 and len(steps) == case['frames']
    folder = OUT/'front'/eid
    folder.mkdir(parents=True, exist_ok=True)
    video = cv2.VideoCapture(str(source.parent/'navigation.mp4'))
    frames = []
    try:
        for i, step in enumerate(steps):
            ok, image = video.read()
            assert ok and image.shape[:2] == (640, 960) and step['frame'] == i
            assert step['terminal'] == (i == len(steps)-1)
            path = folder/f'{i:04d}.jpg'
            if not cv2.imwrite(str(path), image[:480, :640], [cv2.IMWRITE_JPEG_QUALITY, 95]):
                raise IOError(path)
            frames.append(dict(frame=i, path=str(path.relative_to(OUT)), image=sha256(path), terminal=step['terminal']))
        assert not video.read()[0]
    finally:
        video.release()
    save(OUT/'dataset'/(eid+'.json'), dict(case_index=number-1, case_number=number, episode_id=eid,
         real_episode_id=eid, scene=case['scene'], instruction_en=case['instruction'], frames=frames))


def episode_with_targets(eid, candidates, folder):
    row = original_episode(eid, candidates, folder)
    for arm, sub in [('full',''), ('uniform','uniform')]:
        if row[arm] is not None:
            result = pipeline.read(next((folder/eid/sub/'run/cases').glob('*/result.json')))
            last = result['reviews'][-1]
            row[arm+'_alarm_node'] = last['node_frame']
            row[arm+'_target'] = last['rollback_target']['frame']
    if row['direct'] is not None:
        row['direct_alarm_node'] = row['direct']-5
    return row


original_episode = pipeline.episode


def worker():
    selection = pipeline.read(SAMPLE)
    for i, eid in enumerate(selection['episode_ids'], 1):
        save(OUT/'status.json', dict(phase='extracting', completed=i-1, episode=eid, utc=now()))
        extract(i, eid, Path(selection['captures'][eid]))
    save(OUT/'dataset/index.json', dict(episode_ids=selection['episode_ids'], image_root=str(OUT)))
    pipeline.OUT = pipeline.jev.SOURCE = OUT
    pipeline.jev.SAMPLE = SAMPLE
    pipeline.episode = episode_with_targets
    save(OUT/'status.json', dict(phase='jev', utc=now()))
    pipeline.worker()


if __name__ == '__main__':
    if sys.argv[1:] == ['worker']:
        try:
            worker()
        except Exception as exc:
            save(OUT/'status.json', dict(phase='failed', error=repr(exc), utc=now()))
            raise
    else:
        OUT.mkdir(parents=True, exist_ok=False)
        save(OUT/'version.json', dict(git=subprocess.check_output(['git','rev-parse','HEAD'], text=True).strip(),
             hashes={str(p):sha256(p) for p in [Path(__file__), SAMPLE, Path(pipeline.__file__), Path(pipeline.jev.__file__),
                     pipeline.q.SEGMENT_PROMPT,pipeline.q.DEDUP_PROMPT]}))
        with (OUT/'worker.log').open('x') as log:
            proc = subprocess.Popen([sys.executable,'-Bu',__file__,'worker'],cwd=ROOT,stdin=subprocess.DEVNULL,
                                    stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        save(OUT/'worker.json',dict(pid=proc.pid,utc=now()))
        print(proc.pid)
