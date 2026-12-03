"""Ten independent, prefix-only RxR checkpoint reviews; never launch recovery."""
from pathlib import Path
import json
import random
import shutil
import statistics
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.codex_checkpoint_review import DIRECTIONAL_REVISION, run_case
from core.codex_client import CodexConfig, now, save, sha256
from core.codex_deviation_review import FrameGapSampler
from core.codex_node_dedup import prepare_candidates
from core.codex_serial_config import DEFAULTS
from core.codex_serial_guard import BoundedSession

RUN = Path('deviation_progress/rxr30_v006/run_20261127_04_astra62_10')
OUT = ROOT/'outputs'/RUN
REC = ROOT/'experiments'/RUN
SAMPLING = ROOT/'outputs/crossing_analysis/rxr_seed2_400/run_20261123_01/exports/sampler_v002_active_20261127_01/sampling.json'
CONFIG = CodexConfig(model='gpt-6.2-astra',reasoning_effort='medium',timeout_seconds=300,proxy_url='http://127.0.0.1:7892')


def read(path):
    return json.loads(path.read_text())


def launch(archive):
    rows = read(SAMPLING)['cases']
    q75 = statistics.quantiles([len(r['candidates']) for r in rows], n=4, method='inclusive')[2]
    pool = [r for r in rows if len(r['candidates']) <= q75]
    chosen = random.Random(2).sample(pool, 10)
    dataset = archive/'outputs/deviation_progress/rxr30_v006/run_20261123_01/dataset'
    image_root = Path(read(dataset/'index.json')['image_root'])
    manifest = dict(seed=2, q75=q75, eligible=len(pool), model=CONFIG.model, effort=CONFIG.reasoning_effort,
                    source_sha256=sha256(SAMPLING), image_root=str(image_root), dataset=str(dataset),
                    cases={r['episode_id']:r['candidates'] for r in chosen})
    assert len(rows)==30 and len(manifest['cases'])==10
    for eid, raw in manifest['cases'].items():
        d=read(dataset/(eid+'.json'))
        assert d['episode_id']==eid and d['frames'][-1]['terminal']
        prepare_candidates(d,raw)
    OUT.mkdir(parents=True,exist_ok=False)
    save(OUT/'manifest.json',manifest)
    save(REC/'manifest.json',manifest)
    shutil.copy2(__file__,OUT/'launcher_source.py')
    save(OUT/'source.json',dict(commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True,cwd=ROOT).strip(),
                                launcher_sha256=sha256(Path(__file__))))
    (OUT/'source.diff').write_bytes(subprocess.check_output(['git','diff'],cwd=ROOT))
    with (OUT/'queue.log').open('x') as log:
        proc=subprocess.Popen([sys.executable,'-Bu',__file__,'queue'],cwd=ROOT,stdin=subprocess.DEVNULL,
                              stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    print('queue',proc.pid, 'selected',[(k,len(v)) for k,v in manifest['cases'].items()])


def worker(eid):
    return review_episode(eid, read(OUT/'manifest.json'), OUT/eid)


def review_episode(eid, m, destination, config=CONFIG, *, session_class=BoundedSession):
    d=read(Path(m['dataset'])/(eid+'.json'))
    pts=prepare_candidates(d,m['cases'][eid])
    for p in pts:
        p['images']=[i for i in p['images'] if i['label'] in ('F-2','F0','F+2')]
    fronts={f['frame']:dict(image=f['path'],sha256=f['image']) for f in d['frames']}
    end=d['frames'][-1]
    t=end['frame']
    term=dict(id='END',candidate_id=f"C{d['case_number']:02d}:END:F{t}",index=t,ready_at_frame=t,terminal_node=True,
              images=[dict(frame=t,label='F0',path=end['path'],image_id=end['image'])])
    case=dict(case_number=d['case_number'],episode_id=eid,instruction_en=d['instruction_en'],
              nodes=[],terminal_node=term,prompt_revision=DIRECTIONAL_REVISION,observation_offsets=[-2,0,2],
              deviation_review='codex_memory_v002',max_frame_gap=6)
    root=Path(m['image_root'])
    policy=dict(DEFAULTS)
    if 'review_total_seconds' in m:
        policy['codex_total_seconds']=m['review_total_seconds']
    result=run_case(case,root,destination/'review',config,candidate_stream=iter(pts),
                    live_sampler=FrameGapSampler(root,eid,6,live_fronts=fronts),
                    session_factory=lambda folder,config:session_class(folder,config,policy=policy))
    last=result['deviation_reviews'][-1]
    target=result['rollback_target']
    endpoint=next(n for n in result['review_nodes'] if n['candidate_id']==last['current_id'])
    save(destination/'outcome.json',dict(episode_id=eid,stop_reason=result['stop_reason'],rollback_target=target,
         interval=[last['previous_frame'],last['current_frame']],alarm_available_frame=endpoint['ready_at_frame'] if target else None,
         **({'reason':last['answer']['reason']} if 'reason' in last['answer'] else {}),finished_at=now()))


def queue():
    workers={}
    for eid in read(OUT/'manifest.json')['cases']:
        folder=OUT/eid
        folder.mkdir()
        with (folder/'worker.log').open('x') as log:
            workers[eid]=subprocess.Popen([sys.executable,'-Bu',__file__,'worker',eid],stdout=log,stderr=subprocess.STDOUT)
    save(OUT/'workers.json',{eid:w.pid for eid,w in workers.items()})
    codes={eid:w.wait() for eid,w in workers.items()}
    save(OUT/'completion.json',dict(finished_at=now(),exit_codes=codes))


if __name__=='__main__':
    if sys.argv[1]=='launch':
        launch(Path(sys.argv[2]).resolve())
    elif sys.argv[1]=='queue':
        queue()
    elif sys.argv[1]=='worker':
        try:
            worker(sys.argv[2])
        except Exception:
            save(OUT/sys.argv[2]/'error.json',dict(time=now(),error=traceback.format_exc()))
            raise
