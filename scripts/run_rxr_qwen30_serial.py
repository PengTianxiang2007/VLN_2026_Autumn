"""Queue the frozen RxR cohort behind the retained GPU1 latency experiment."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core.codex_client import now, save, sha256
from scripts import run_rxr_api_latency3 as bench
from scripts.run_rxr_latency_serial import OUT as PILOT
REL=Path('deviation_progress/rxr30_v006/run_20261128_qwen30_serial_01')
OUT=ROOT/'outputs'/REL
REC=ROOT/'experiments'/REL
SERVICE=PILOT/'qwen_service'
read=bench.read

def summarize(folder):
    timing=read(folder/'timing.json')
    dedup=read(next((folder/'dedup/cases').glob('*/result.json')))
    deviation=read(next((folder/'run/cases').glob('*/result.json')))
    errors=sum(g['errors']['calls'] for g in timing['groups'].values())
    valid=not errors and deviation['stop_reason'] in ('first_deviation','all_nodes_reviewed')
    frames={n['id']:n['index'] for n in dedup['nodes']}
    retained=[dict(id=f'S{i:02d}',candidate_id=n,frame=frames[n]) for i,n in enumerate(dedup['final_active_ids'],1)]
    alarm=next((v for v in deviation['reviews'] if v.get('answer',{}).get('verdict')=='deviated'),None)
    return dict(valid=valid,request_errors=errors,retained=retained,
                reviewed=len(deviation['reviews']),stop_reason=deviation['stop_reason'],
                alarm_interval=[alarm['from_frame'],alarm['to_frame']] if alarm else None,
                alarm_available_frame=alarm['available_at_frame'] if alarm else None,
                rollback_target=alarm.get('rollback_target') if alarm else None,
                case_seconds=timing['case_seconds'],timings=timing['groups'],source=str(folder))

def queue():
    ids=read(OUT/'plan.json')['ids']
    while not (PILOT/'qwen/summary.json').exists():
        # If the three-case client exits early, continue with all missing cases.
        client_pid=read(SERVICE/'queue.json')['pid']
        if not Path('/proc',str(client_pid)).exists():break
        time.sleep(3)
    bench.LOCAL=read(SERVICE/'server.json')['endpoint']
    results={}
    for eid in ids:
        save(OUT/'status.json',dict(phase='running',episode_id=eid,completed=len(results),utc=now()))
        pilot=PILOT/'qwen'/eid
        row=None
        if eid in bench.IDS and (pilot/'timing.json').exists():
            row=summarize(pilot)
            if row['valid']:row['reused_serial_pilot']=True
        if not row or not row['valid']:
            for attempt in (1,2):
                bench.OUT=OUT/f'attempt_{attempt}'
                folder=bench.OUT/eid
                folder.mkdir(parents=True)
                try:
                    bench.worker(eid)
                    row=summarize(folder)
                    row['reused_serial_pilot']=False
                    if row['valid']:break
                except Exception:
                    row=dict(valid=False,source=str(folder),error=traceback.format_exc())
                    save(folder/'technical.json',row)
        results[eid]=row
        save(OUT/'results.json',results)
    save(OUT/'status.json',dict(phase='finished',completed=len(results),valid=sum(v['valid'] for v in results.values()),
                                technical=[k for k,v in results.items() if not v['valid']],utc=now()))

if __name__=='__main__':
    if sys.argv[1]=='submit':
        m=read(bench.SOURCE);ids=list(m['cases'])
        assert len(ids)==len(set(ids))==30 and set(bench.IDS)<=set(ids)
        OUT.mkdir(parents=True);REC.mkdir(parents=True)
        plan=dict(ids=ids,service=str(SERVICE/'server.json'),after=str(PILOT/'qwen/summary.json'),model='Qwen3.8-27B-FP8',
                  concurrency=1,seed=2,thinking=False,terminal_appended=False,source=str(bench.SOURCE),
                  source_sha256=sha256(bench.SOURCE),code_sha256=sha256(Path(__file__)),worker_sha256=sha256(Path(bench.__file__)),
                  git=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),created=now())
        save(REC/'plan.json',plan);save(OUT/'plan.json',plan)
        save(OUT/'status.json',dict(phase='queued_after_serial_pilot',completed=0,utc=now()))
        with (OUT/'scheduler.log').open('xb') as f:
            p=subprocess.Popen([sys.executable,'-Bu',__file__,'run'],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)
        save(OUT/'queue.json',dict(pid=p.pid,utc=now()));print(p.pid)
    else:queue()
