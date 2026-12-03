"""Measure direct DeepSeek API latency with one sequential worker per episode."""
import importlib.util
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time
import traceback
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts import run_deviation_progress_review as review
from core.codex_client import save,now,sha256
REL=Path('deviation_progress/rxr30_v006/run_20261128_api_latency3_01')
LOCAL=os.environ.get('RXR_LATENCY_LOCAL')
if LOCAL:
    REL=Path('deviation_progress/rxr30_v006/run_20261128_qwen_latency3_01')
OUT=ROOT/'outputs'/REL
REC=ROOT/'experiments'/REL
SOURCE=ROOT/'outputs/recovery_ablation/rxr30/run_20261127_01/manifest.json'
DEDUP=ROOT/'experiments/crossing_checkpoint/online_sampling_v001/review_snapshot_20261112/node_deduplication/v001_run02_all'
PROMPT=ROOT/'experiments/deviation_progress/v003/run_20261112_05/snapshot/run/prompt_zh.txt'
IDS=('1504','6858','8272')
def read(p):return json.loads(p.read_bytes())
def stats(values):
    return dict(calls=len(values),seconds=sum(values),mean=statistics.mean(values) if values else None,median=statistics.median(values) if values else None)
def worker(eid, *, dedup_prompt=None, dedup_validator=None, dedup_response_format=None, segment_prompt=None, model_call=None):
    key='LOCAL-VLLM-NO-AUTH' if LOCAL else Path('/mnt/nas/gezuhao/PengTianxiang/codex-deepseek/secrets/deepseek.key').read_text().strip()
    m=read(SOURCE);d=read(Path(m['dataset'])/(eid+'.json')); folder=OUT/eid
    spec=importlib.util.spec_from_file_location('historical_dedup',DEDUP/'run_dedup.py');dd=importlib.util.module_from_spec(spec);spec.loader.exec_module(dd)
    if dedup_validator is not None:
        dd.validate=dedup_validator
    dd.SITE=Path(m['image_root']);dd.RUN=folder/'dedup'
    settings=read(DEDUP/'manifest.json')['request_settings'];nodes=[]
    if LOCAL:
        if not LOCAL.startswith('http://127.0.0.1:'):raise ValueError('Expected local vLLM')
        dd.API=review.API=LOCAL
        settings=dict(model='route53-qwen27b',temperature=0,top_p=1,seed=2,max_tokens=8192,chat_template_kwargs={'enable_thinking':False},response_format={'type':'json_object'})
    for cand in m['cases'][eid]:
        t=cand['index'];images=[]
        for delta in range(-2,3):
            f=t+delta;entry=dict(frame=f,label='F0' if not delta else f'F{delta:+d}')
            if f<0:entry['missing']=True
            else:entry.update(path=d['frames'][f]['path'],image_id=d['frames'][f]['image'])
            images.append(entry)
        nodes.append(dict(cand,candidate_id=f"C{d['case_number']:02d}:{cand['id']}:F{t}",ready_at_frame=cand['emittedAt'],images=images))
    start=time.monotonic()
    dedup_settings = {**settings, 'response_format':dedup_response_format} if dedup_response_format is not None else settings
    first=dd.run_case(dict(case_number=d['case_number'],nodes=nodes),key,dedup_prompt or (DEDUP/'prompt_zh.txt').read_text(),dedup_settings)
    after=time.monotonic()
    kept=[dict(n,id=f'S{idx:02d}') for idx,n in enumerate([n for n in nodes if n['id'] in first['final_active_ids']],1)]
    d.update(nodes=kept,terminal_frame=d['frames'][-1]['frame'],final_active_ids=[n['id'] for n in kept],image_paths={f['image']:str(dd.SITE/f['path']) for f in d['frames']})
    result=review.run_case(d,str(folder),key,segment_prompt or PROMPT.read_text(),settings,model_call=model_call)
    elapsed=time.monotonic()-start
    timings={}
    for label,rows in [('dedup',[v for v in first['decisions'] if v['needs_model']]),('initialization',[v for v in result['reviews'] if v['mode']=='initialization']),('segment',[v for v in result['reviews'] if v['mode']=='segment'])]:
        timings[label]=dict(success=stats([v['elapsed_seconds'] for v in rows if v['status']=='ok']),errors=stats([v['elapsed_seconds'] for v in rows if v['status']!='ok']))
    save(folder/'timing.json',dict(groups=timings,case_seconds=elapsed,dedup_stage_seconds=after-start,rule_skips=len(nodes)-first['summary']['model_calls'],stop=result['stop_reason'],finished=now()))
if __name__=='__main__':
    if sys.argv[1]=='submit':
        OUT.mkdir(parents=True);REC.mkdir(parents=True,exist_ok=True)
        plan=dict(ids=IDS,processes=3,model='deepseek-flash',effort='high',direct=True,terminal_appended=False,created=now(),git=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),source={str(f.relative_to(ROOT)):sha256(f) for f in [Path(__file__),DEDUP/'run_dedup.py',DEDUP/'prompt_zh.txt',PROMPT,Path(review.__file__)]})
        save(OUT/'plan.json',plan);save(REC/'plan.json',plan)
        with (OUT/'scheduler.log').open('xb') as f:
            q=subprocess.Popen([sys.executable,'-Bu',__file__,'schedule'],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
        print(q.pid)
    elif sys.argv[1]=='schedule':
        jobs={};start=time.monotonic()
        for eid in IDS:
            d=OUT/eid;d.mkdir()
            with (d/'worker.log').open('xb') as f:jobs[eid]=subprocess.Popen([sys.executable,'-Bu',__file__,eid],stdout=f,stderr=subprocess.STDOUT)
        save(OUT/'workers.json',{e:p.pid for e,p in jobs.items()})
        codes={e:p.wait() for e,p in jobs.items()}
        save(OUT/'summary.json',dict(wall_seconds=time.monotonic()-start,exit_codes=codes,cases={e:read(OUT/e/'timing.json') for e in IDS if (OUT/e/'timing.json').exists()}))
    else:
        for k in list(os.environ):
            if k.lower() in ('http_proxy','https_proxy','all_proxy'):os.environ.pop(k)
        os.environ.update(NO_PROXY='*',no_proxy='*')
        worker(sys.argv[1])
