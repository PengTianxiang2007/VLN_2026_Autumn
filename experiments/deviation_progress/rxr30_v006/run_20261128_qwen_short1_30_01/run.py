"""Run the frozen Qwen short-output contracts sequentially on the RxR cohort."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from core.codex_client import now, save, sha256
from experiments.deviation_progress.rxr30_v006.run_20261128_qwen_deviation_prompt3_01 import run as deviation
from scripts import run_rxr_api_latency3 as bench
from scripts.run_rxr_qwen30_serial import summarize

OUT = ROOT / 'outputs' / HERE.parent.relative_to(ROOT / 'experiments') / 'run_20261128_qwen_short1_30_02'
BASELINE = OUT.parent / 'run_20261128_qwen30_serial_01'
DEDUP_PROMPT = HERE / 'dedup_prompt_zh.txt'
SEGMENT_PROMPT = deviation.HERE / 'qwen_short_v1_prompt_zh.txt'
ENDPOINT = 'http://127.0.0.1:49049/v1'

def object_schema(**fields):
    return dict(type='object', properties=fields, required=list(fields), additionalProperties=False)


def response_format(name, schema):
    return dict(type='json_schema', json_schema=dict(name=name, strict=True, schema=schema))


DEDUP_FORMAT = response_format('dedup', object_schema(relation=dict(type='string', enum=['same', 'different'])))
CONSISTENT = object_schema(verdict=dict(type='string', enum=['consistent']),
                           semantic_progress=dict(type='string', minLength=1))
UNCONFIRMED = object_schema(verdict=dict(type='string', enum=['deviated', 'uncertain']),
                            semantic_progress=dict(type='null'))
REVIEW_FORMATS = {
    'initialization': response_format('initialization', CONSISTENT),
    'segment': response_format('segment', dict(anyOf=[CONSISTENT, UNCONFIRMED])),
}


def short_relation(answer, previous, current):
    if answer not in ({"relation": "same"}, {"relation": "different"}):
        raise ValueError('Expected a single relation field with same or different')
    return answer


def short_verdict(answer, request):
    deviation.validate_short(answer, request)
    if request['mode'] == 'initialization' and answer['verdict'] != 'consistent':
        raise ValueError('Initialization must establish the first node')
    return answer


def short_call(request, site, key, prompt, settings, folder):
    settings = {**settings, 'response_format': REVIEW_FORMATS[request['mode']]}
    return bench.review.call_model(request, site, key, prompt, settings, folder,
                                   api_base=ENDPOINT, validate_answer=short_verdict)


def prepare():
    baseline_plan = bench.read(BASELINE / 'plan.json')
    ids = baseline_plan['ids']
    assert len(ids) == len(set(ids)) == 30 and ids == list(bench.read(bench.SOURCE)['cases'])
    assert baseline_plan['source_sha256'] == sha256(bench.SOURCE)
    assert sha256(SEGMENT_PROMPT) == bench.read(deviation.OUT / 'plan.json')['prompt_sha256']['short']
    OUT.mkdir(parents=True, exist_ok=False)
    sources = [Path(__file__), Path(bench.__file__), Path(bench.review.__file__),
               Path(deviation.__file__), bench.DEDUP / 'run_dedup.py', ROOT / 'scripts/run_rxr_qwen30_serial.py',
               DEDUP_PROMPT, SEGMENT_PROMPT]
    for source in sources:
        dest = OUT / 'source' / source.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
    plan = dict(ids=ids, sample_seed=2, model='route53-qwen27b', endpoint=ENDPOINT, gpu=1, concurrency=1,
                thinking=False, terminal_appended=False, attempts_per_case=2, dedup_relations=['same','different'], created=now(),
                response_formats={'dedup':DEDUP_FORMAT, **REVIEW_FORMATS},
                git=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
                manifest=str(bench.SOURCE), manifest_sha256=sha256(bench.SOURCE), baseline=str(BASELINE),
                source_sha256={str(p.relative_to(ROOT)):sha256(p) for p in sources})
    save(OUT / 'plan.json', plan)
    save(OUT / 'status.json', dict(phase='queued', completed=0, total=len(ids), utc=now()))
    with (OUT / 'worker.log').open('x') as log:
        proc = subprocess.Popen([sys.executable, '-Bu', __file__, 'run'], cwd=ROOT, stdin=subprocess.DEVNULL,
                                stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    save(OUT / 'worker.json', dict(pid=proc.pid, utc=now()))
    print(proc.pid, flush=True)


def run():
    for key in list(os.environ):
        if key.lower() in ('http_proxy','https_proxy','all_proxy'):
            del os.environ[key]
    os.environ.update(no_proxy='*', NO_PROXY='*')
    bench.LOCAL = ENDPOINT
    plan = bench.read(OUT / 'plan.json')
    original = bench.read(BASELINE / 'results.json')
    dd_prompt, seg_prompt = DEDUP_PROMPT.read_text(), SEGMENT_PROMPT.read_text()
    results = {}
    batch = time.monotonic()
    for eid in plan['ids']:
        start = time.monotonic()
        for attempt in (1, 2):
            bench.OUT = OUT / f'attempt_{attempt}'
            folder = bench.OUT / eid
            folder.mkdir(parents=True, exist_ok=False)
            save(OUT / 'status.json', dict(phase='running', episode_id=eid, attempt=attempt,
                 completed=len(results), valid=sum(r['valid'] for r in results.values()), total=30, utc=now()))
            try:
                bench.worker(eid, dedup_prompt=dd_prompt, dedup_validator=short_relation, dedup_response_format=DEDUP_FORMAT,
                             segment_prompt=seg_prompt, model_call=short_call)
                row = summarize(folder)
            except Exception:
                row = dict(valid=False, source=str(folder), error=traceback.format_exc())
                save(folder / 'technical.json', row)
            if row['valid']:
                break
        row.update(attempts=attempt, wall_including_retries=round(time.monotonic()-start,3))
        results[eid] = row
        save(OUT / 'results.json', results)
        print(eid, 'valid' if row['valid'] else 'technical', row.get('stop_reason'), flush=True)
    matched = [eid for eid in results if results[eid]['valid'] and original[eid]['valid']]
    alarms = [eid for eid,r in results.items() if r['valid'] and r['alarm_interval']]
    technical = [eid for eid,r in results.items() if not r['valid']]
    alarms_original = [eid for eid in matched if original[eid]['alarm_interval']]
    alarms_current = [eid for eid in matched if results[eid]['alarm_interval']]
    summary = dict(completed=len(results), valid=len(results)-len(technical), technical=technical,
                   alarm_ids=alarms, matched_ids=matched, original_alarm_ids_matched=alarms_original,
                   compact_alarm_ids_matched=alarms_current,
                   same_alarm_status=sum((eid in alarms_original)==(eid in alarms_current) for eid in matched),
                   seconds_matched={name:round(sum(data[eid]['case_seconds'] for eid in matched),3)
                                    for name,data in [('original',original),('compact',results)]},
                   batch_wall_seconds=round(time.monotonic()-batch,3), finished=now())
    save(OUT / 'summary.json', summary)
    save(OUT / 'status.json', dict(phase='finished', **summary))


if __name__ == '__main__':
    if sys.argv[1:] == ['run']:
        run()
    else:
        prepare()
