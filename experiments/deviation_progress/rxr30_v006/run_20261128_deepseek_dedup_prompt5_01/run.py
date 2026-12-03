"""Time two output formats on five frozen RxR comparisons, one call at a time."""
import getpass
import hashlib
import importlib.util
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / 'outputs' / HERE.relative_to(ROOT / 'experiments')
COHORT = ROOT / 'outputs/deviation_progress/rxr30_v006/run_20261128_qwen30_serial_01/results.json'
SNAPSHOT = ROOT / 'experiments/crossing_checkpoint/online_sampling_v001/review_snapshot_20261112/node_deduplication/v001_run02_all'
SAMPLES = [('7076', 'S02'), ('7076', 'S03'), ('7076', 'S06'), ('7076', 'S08'), ('9383', 'S02')]
RELATIONS = ('same', 'different', 'uncertain')


def read(path):
    return json.loads(path.read_bytes())


def validate_short(answer, a, b):
    if not isinstance(answer, dict) or set(answer) != {'relation'} or answer['relation'] not in RELATIONS:
        raise ValueError('Expected exactly one relation field with a permitted value')
    return answer


def main():
    spec = importlib.util.spec_from_file_location('frozen_dedup', SNAPSHOT / 'run_dedup.py')
    dd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dd)
    original_validator = dd.validate
    source = read(ROOT / 'outputs/recovery_ablation/rxr30/run_20261127_01/manifest.json')
    dd.SITE = Path(source['image_root'])
    cohort = read(COHORT)
    settings = read(SNAPSHOT / 'manifest.json')['request_settings']
    original = (SNAPSHOT / 'prompt_zh.txt').read_text()
    prefix, marker, _ = original.partition('【输出】')
    assert marker and dd.API == 'https://api.deepseek.com'
    prompts = {'original': original, 'short': prefix + marker + '\n' + (HERE / 'short_output.txt').read_text()}
    for k in list(os.environ):
        if k.lower() in ('http_proxy', 'https_proxy', 'all_proxy'):
            del os.environ[k]
    samples = []
    for episode, candidate in SAMPLES:
        folder = next((Path(cohort[episode]['source']) / 'dedup/cases').glob('*/result.json')).parent
        case = read(folder / 'result.json')
        request = read(folder / 'requests' / (candidate + '.request.json'))
        nodes = {n['id']: n for n in case['nodes']}
        assert request['prompt_sha256'] == hashlib.sha256(original.encode()).hexdigest()
        samples.append((episode, nodes[request['previous_id']], nodes[candidate]))
    OUT.mkdir(parents=True, exist_ok=False)
    dd.save(OUT / 'plan.json', {
        'samples': SAMPLES, 'settings': settings, 'endpoint': dd.API, 'concurrency': 1,
        'prompt_sha256': {v: hashlib.sha256(p.encode()).hexdigest() for v, p in prompts.items()},
        'benchmark_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'frozen_compare_sha256': hashlib.sha256((SNAPSHOT / 'run_dedup.py').read_bytes()).hexdigest(),
        'started': dd.now()
    })
    for v, prompt in prompts.items():
        (OUT / (v + '_prompt.txt')).write_text(prompt)
    key = getpass.getpass('DeepSeek API key (hidden): ').strip()
    rows = []
    for i, (episode, a, b) in enumerate(samples):
        order = ('original', 'short') if i % 2 == 0 else ('short', 'original')
        for version in order:
            target = OUT / episode / b['id'] / version
            target.mkdir(parents=True)
            dd.validate = original_validator if version == 'original' else validate_short
            result = dd.compare(a, b, key, prompts[version], settings, target, lambda *args, **kwargs: None)
            usage = result.get('response', {}).get('usage', {})
            thinking = (usage.get('completion_tokens_details') or {}).get('reasoning_tokens')
            generated = usage.get('completion_tokens')
            row = {
                'episode': episode, 'A': a['candidate_id'], 'B': b['candidate_id'], 'version': version,
                'seconds': result['elapsed_seconds'], 'status': result['status'], 'http': result.get('http_status'),
                'relation': result.get('answer', {}).get('relation'), 'input_tokens': usage.get('prompt_tokens'),
                'total_output_tokens': generated, 'reasoning_tokens': thinking,
                'visible_tokens': generated - thinking if thinking is not None and generated is not None else None,
                'cached_tokens': usage.get('prompt_cache_hit_tokens'), 'utc': result['completed_at'],
            }
            rows.append(row)
            dd.save(OUT / 'calls.json', rows)
            print(json.dumps(row, ensure_ascii=False), flush=True)
            if result['status'] != 'ok' and 'response' not in result:
                raise RuntimeError(result.get('error', 'API call failed'))


if __name__ == '__main__':
    main()
