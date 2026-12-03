"""Apply the three frozen Qwen alarm policies to the archived VLNVerse 43."""
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0,str(ROOT))
from experiments.deviation_progress.rxr30_v006.run_20261128_success50_three_01 import run as pipeline
from core.codex_client import now, sha256
from scripts.run_deviation_progress_review import save

OUT = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
SOURCE = ROOT/'experiments/deviation_progress/codex_memory_v002/run_20261126_01_terra_xhigh43/input.json'
read = pipeline.read


def prepare():
    data=read(SOURCE)
    images=pipeline.ARCH/data['image_root']
    mapping={}
    assert (data['sampler_version'],data['sampler_mode'])==('v002','active')
    for case in data['cases']:
        eid=case['episode_id']
        records=map(json.loads,(images/'inputs'/eid/'observations.jsonl').read_text().splitlines())
        frames=[]
        for i,r in enumerate(records):
            assert r['step']==i and r['episode_id']==eid
            im=r['native_front']
            frames.append(dict(frame=i,path=im['image'],image=im['sha256'],terminal=False))
        frames[-1]['terminal']=True
        assert frames[-1]['frame']==case['terminal_node']['index']
        save(OUT/'dataset'/(eid+'.json'),dict(case,frames=frames))
        mapping[eid]=case['nodes']
    assert len(mapping)==len(data['cases'])==43
    save(OUT/'manifest.json',dict(cases=mapping,dataset=str(OUT/'dataset'),image_root=str(images),seed=2,
        source=str(SOURCE),sha256=sha256(SOURCE),runner_sha256=sha256(Path(__file__)),shared_protocol_sha256=sha256(Path(pipeline.__file__)),
        git=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()))


def worker():
    m=read(OUT/'manifest.json')
    pipeline.OUT=OUT
    pipeline.jev.SOURCE=Path(m['image_root'])
    pipeline.q.bench.SOURCE=OUT/'manifest.json'
    pipeline.q.bench.LOCAL=pipeline.q.ENDPOINT
    os.environ.update(NO_PROXY='*',no_proxy='*')
    rows={}
    for eid,candidates in m['cases'].items():
        for attempt in (1,2):
            save(OUT/'status.json',dict(phase='running',episode=eid,completed=len(rows),attempt=attempt,utc=now()))
            folder=OUT/f'attempt_{attempt}'
            (folder/eid).mkdir(parents=True)
            try:
                row=pipeline.episode(eid,candidates,folder)
                for arm,sub in [('full',''),('uniform','uniform')]:
                    if row[arm] is not None:
                        result=read(next((folder/eid/sub/'run/cases').glob('*/result.json')))
                        last=result['reviews'][-1]
                        row[arm+'_alarm_node']=last['node_frame']
                        row[arm+'_target']=last['rollback_target']['frame']
                if row['direct'] is not None:row['direct_alarm_node']=row['direct']-5
                break
            except Exception as exc:
                row=dict(valid=False,error=repr(exc))
                save(folder/eid/'technical.json',row)
        annotation=read(Path(m['image_root'])/'evaluation/episodes'/(eid+'.json'))['annotation']
        events=sorted(annotation['events'],key=lambda e:e['decision_step_estimate'])
        row['annotated_events']=[{k:e[k] for k in ('decision_interval_steps','decision_step_estimate','confirmed_wrong_step')} for e in events]
        rows[eid]=row
        save(OUT/'results.json',rows)
    valid=[r for r in rows.values() if r['valid']]
    summary={}
    for arm in ('full','uniform','direct'):
        marked=[r for r in valid if r[arm] is not None and r['annotated_events']]
        summary[arm]=dict(alarms=sum(r[arm] is not None for r in valid),
            signed_delays=[r[arm]-r['annotated_events'][0]['decision_step_estimate'] for r in marked])
    save(OUT/'status.json',dict(phase='finished',completed=len(rows),valid=len(valid),summary=summary,utc=now()))


if __name__=='__main__':
    if sys.argv[1:]==['worker']:
        try:worker()
        except Exception as exc:
            save(OUT/'status.json',dict(phase='failed',error=repr(exc),utc=now()))
            raise
    else:
        OUT.mkdir(parents=True,exist_ok=False)
        prepare()
        with (OUT/'worker.log').open('x') as log:
            proc=subprocess.Popen([sys.executable,'-Bu',__file__,'worker'],cwd=ROOT,stdout=log,
                stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)
        save(OUT/'worker.json',dict(pid=proc.pid,utc=now()))
        print(proc.pid)
