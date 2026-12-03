"""Matched-count uniform checkpoints with the frozen Qwen reviewer."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from experiments.deviation_progress.rxr30_v006.run_20261128_qwen_short1_30_01 import run as q
from scripts.rxr_ablation_reviews import uniform_frames
from core.codex_client import now, save, sha256

OUT = ROOT / 'outputs' / HERE.relative_to(ROOT/'experiments')
read = q.bench.read


def run():
    os.environ.update(NO_PROXY='*', no_proxy='*')
    baseline = read(q.OUT/'results.json')
    manifest = read(q.bench.SOURCE)
    labels = ROOT/'outputs/crossing_analysis/rxr_seed2_400/run_20261123_01/exports/sampler_v002_active_20261127_01/cases.js'
    annotations = {c['id']:c for c in json.loads(labels.read_text().split('=',1)[1].strip().removesuffix(';'))}
    assert len(baseline)==30 and all(v['valid'] for v in baseline.values())
    plans = {}
    for eid,b in baseline.items():
        d = read(Path(manifest['dataset'])/(eid+'.json'))
        frames = uniform_frames(len(b['retained']), d['frames'][-1]['frame'])
        assert frames and len(set(frames))==len(b['retained'])
        plans[eid] = frames
    save(OUT/'plan.json',dict(created=now(),frames=plans,baseline=str(q.OUT),seed=2,endpoint=q.ENDPOINT,
         git=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
         hashes={str(f):sha256(f) for f in (Path(__file__),Path(q.__file__),q.SEGMENT_PROMPT,
            Path(q.bench.review.__file__),ROOT/'scripts/rxr_ablation_reviews.py',q.OUT/'results.json',labels)}))
    rows={}
    for eid,frames in plans.items():
        d=read(Path(manifest['dataset'])/(eid+'.json'))
        d['nodes']=[dict(id=f'S{i:02d}',index=f,emittedAt=f+5) for i,f in enumerate(frames,1)]
        d.update(final_active_ids=[n['id'] for n in d['nodes']],terminal_frame=d['frames'][-1]['frame'],
                 image_paths={f['image']:str(Path(manifest['image_root'])/f['path']) for f in d['frames']})
        base=baseline[eid]
        source=next((Path(base['source'])/'run/cases').glob('*/S01.request.json'))
        settings=read(source)['settings']
        start=time.monotonic()
        for attempt in (1,2):
            save(OUT/'status.json',dict(phase='running',completed=len(rows),episode=eid,attempt=attempt,utc=now()))
            folder=OUT/f'attempt_{attempt}'/eid
            try:
                result=q.bench.review.run_case(d,str(folder),'LOCAL-VLLM-NO-AUTH',q.SEGMENT_PROMPT.read_text(),settings,model_call=q.short_call)
                valid=all(r['status']=='ok' for r in result['reviews'])
                last=result['reviews'][-1]
                alarm=last['available_at_frame'] if valid and result['stop_reason']=='first_deviation' else None
                row=dict(valid=valid,alarm=alarm,interval=[last['from_frame'],last['to_frame']] if alarm is not None else None,
                         target=last.get('rollback_target') if valid else None,reviewed=len(result['reviews']))
            except Exception as exc:
                row=dict(valid=False,error=repr(exc))
            if row['valid']:break
        decision=annotations[eid]['decision']
        row.update(baseline_alarm=base['alarm_available_frame'],baseline_target=base['rollback_target'],
                   baseline_interval=base['alarm_interval'],decision=decision,confirm=annotations[eid]['confirm'],
                   count=len(frames),seconds=round(time.monotonic()-start,3),attempt=attempt)
        rows[eid]=row
        save(OUT/'results.json',rows)
    valid=[r for r in rows.values() if r['valid']]
    summary={}
    for field in ('alarm','baseline_alarm'):
        alarmed=[r for r in valid if r[field] is not None]
        summary[field]=dict(alarmed=len(alarmed),early=sum(r[field]<r['decision'] for r in alarmed),
            at_or_after_decision=sum(r[field]>=r['decision'] for r in alarmed),
            signed_delays=[r[field]-r['decision'] for r in alarmed])
    save(OUT/'status.json',dict(phase='finished',completed=len(rows),paired_valid=len(valid),summary=summary,utc=now()))


if __name__=='__main__':
    if sys.argv[1:]==['worker']:
        run()
    else:
        OUT.mkdir(parents=True,exist_ok=False)
        shutil.copy2(__file__,OUT/'launcher.py')
        with (OUT/'worker.log').open('x') as log:
            proc=subprocess.Popen([sys.executable,'-Bu',__file__,'worker'],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,
                                  stdin=subprocess.DEVNULL,start_new_session=True)
        save(OUT/'worker.json',dict(pid=proc.pid,utc=now()))
        print(proc.pid)
