"""Replay the two completed DeepSeek prompt arms on the retained GPU1 Qwen endpoint."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import time
from urllib.request import build_opener, ProxyHandler

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / 'outputs' / HERE.relative_to(ROOT / 'experiments')
PREVIOUS = OUT.with_name('run_20261128_deepseek_dedup_prompt5_01')
BENCH = HERE.with_name(PREVIOUS.name) / 'run.py'
SERVICE = ROOT / 'outputs/spotter/run_20261128_03/retained_gpu1_long.json'
METRICS = ('num_requests_running', 'num_requests_waiting', 'request_success_total',
           'time_to_first_token_seconds_sum', 'request_queue_time_seconds_sum', 'request_decode_time_seconds_sum')


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def counters(opener):
    with opener.open('http://127.0.0.1:49049/metrics', timeout=10) as response:
        lines = response.read().decode().splitlines()
    return {name: sum(float(l.split()[-1]) for l in lines if l.startswith('vllm:' + name + '{'))
            for name in METRICS}


def main():
    bench = module('paired_bench', BENCH)
    dd = module('frozen_dedup', bench.SNAPSHOT / 'run_dedup.py')
    read = bench.read
    comparisons = read(PREVIOUS / 'calls.json')
    assert len(comparisons) == 10 and all(r['status'] == 'ok' for r in comparisons)
    service = read(SERVICE)
    assert service['endpoint'] == 'http://127.0.0.1:49049' and service['gpu'] == 1
    dd.API = service['endpoint'] + '/v1'
    dd.SITE = Path(read(ROOT / 'outputs/recovery_ablation/rxr30/run_20261127_01/manifest.json')['image_root'])
    original_validator = dd.validate
    for k in list(os.environ):
        if k.lower() in ('http_proxy', 'https_proxy', 'all_proxy'):
            del os.environ[k]
    opener = build_opener(ProxyHandler({}))
    cohort = read(bench.COHORT)
    prompts = {v: (PREVIOUS / (v + '_prompt.txt')).read_text() for v in ('original', 'short')}
    baseline = read(PREVIOUS / 'plan.json')
    assert all(hashlib.sha256(p.encode()).hexdigest() == baseline['prompt_sha256'][v] for v, p in prompts.items())
    OUT.mkdir(parents=True, exist_ok=False)
    dd.save(OUT / 'plan.json', {'prior_plan': str(PREVIOUS / 'plan.json'), 'order': baseline['samples'],
                                 'prompt_sha256': baseline['prompt_sha256'], 'service': service,
                                 'concurrency': 1, 'started': dd.now(),
                                 'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})
    rows = []
    for pair in comparisons:
        episode, version = pair['episode'], pair['version']
        candidate = pair['B'].split(':')[1]
        folder = next((Path(cohort[episode]['source']) / 'dedup/cases').glob('*/result.json')).parent
        original = read(folder / 'requests' / (candidate + '.request.json'))
        settings = original['settings']
        assert settings['model'] == 'route53-qwen27b' and not settings['chat_template_kwargs']['enable_thinking']
        nodes = {n['id']: n for n in read(folder / 'result.json')['nodes']}
        a, b = nodes[original['previous_id']], nodes[candidate]
        assert (a['candidate_id'], b['candidate_id']) == (pair['A'], pair['B'])
        target = OUT / episode / candidate / version
        target.mkdir(parents=True)
        dd.validate = original_validator if version == 'original' else bench.validate_short
        before = counters(opener)
        while before['num_requests_running'] or before['num_requests_waiting']:
            time.sleep(2)
            before = counters(opener)
        result = dd.compare(a, b, 'LOCAL-VLLM-NO-AUTH', prompts[version], settings, target, lambda *args, **kwargs: None)
        after = counters(opener)
        single = after['request_success_total'] - before['request_success_total'] == 1
        usage = result.get('response', {}).get('usage', {})
        row = {
            'episode': episode, 'A': pair['A'], 'B': pair['B'], 'version': version,
            'seconds': result['elapsed_seconds'], 'status': result['status'], 'http': result.get('http_status'),
            'relation': result.get('answer', {}).get('relation'), 'input_tokens': usage.get('prompt_tokens'),
            'visible_tokens': usage.get('completion_tokens'), 'utc': result['completed_at'],
            'single_metric_increment': single,
            'metric_deltas': {k: round(after[k] - before[k], 6) for k in METRICS[3:]} if single else None,
        }
        rows.append(row)
        dd.save(OUT / 'calls.json', rows)
        print(json.dumps(row), flush=True)
        if 'response' not in result:
            raise RuntimeError(result.get('error', 'Local call failed'))


if __name__ == '__main__':
    main()
