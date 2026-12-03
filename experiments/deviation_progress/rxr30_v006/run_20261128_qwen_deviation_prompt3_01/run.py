"""Compare two output formats using frozen nonzero RxR intervals and the original reviewer."""
import json
import os
from pathlib import Path
import sys
import time
from urllib.request import ProxyHandler, build_opener

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / 'outputs' / HERE.relative_to(ROOT / 'experiments')
COHORT = OUT.parent / 'run_20261128_qwen30_serial_01/results.json'
PROMPT = ROOT / 'experiments/deviation_progress/v003/run_20261112_05/snapshot/run/prompt_zh.txt'
SAMPLES = [('1825', 'S02', 'deviated'), ('1504', 'S02', 'consistent'), ('6858', 'S04', 'uncertain')]

sys.path.insert(0, str(ROOT))
from scripts import run_deviation_progress_review as review
from experiments.deviation_progress.rxr30_v006.run_20261128_qwen_dedup_prompt5_01.run import counters, METRICS


def read(path):
    return json.loads(path.read_bytes())


def validate_short(answer, request):
    if not isinstance(answer, dict) or set(answer) != {'verdict', 'semantic_progress'}:
        raise ValueError('Expected only verdict and semantic_progress')
    verdict, progress = answer['verdict'], answer['semantic_progress']
    if verdict == 'consistent':
        if not isinstance(progress, str) or not any('\u4e00' <= c <= '\u9fff' for c in progress):
            raise ValueError('Expected nonempty Chinese cumulative progress')
    elif verdict not in ('deviated', 'uncertain') or progress is not None:
        raise ValueError('Invalid verdict or progress')
    return answer


def main():
    for key in list(os.environ):
        if key.lower() in ('http_proxy', 'https_proxy', 'all_proxy'):
            del os.environ[key]
    opener = build_opener(ProxyHandler({}))
    cohort = read(COHORT)
    original = PROMPT.read_text()
    prefix, marker, old_output = original.partition('只输出一个合法 JSON 对象，不要 Markdown 或长篇推理。')
    # Keep the original input constraint about valid and renumbered nodes.
    node_rule, old_array_rule = old_output.split('本轮只提供')[-1].split('uncertainties 必须始终是数组')
    assert marker and old_array_rule
    short = prefix + (HERE / 'short_output.txt').read_text().strip() + '\n\n本轮只提供' + node_rule + '\n'
    prompts = {'original': original, 'short': short}
    OUT.mkdir(parents=True, exist_ok=False)
    for version, prompt in prompts.items():
        (OUT / (version + '_prompt.txt')).write_text(prompt)
    review.save(OUT / 'plan.json', {
        'samples': SAMPLES, 'git': '27abd48839c66f95605d59451c5bfbc19d2cb737',
        'started': review.now(), 'endpoint': 'http://127.0.0.1:49049/v1', 'concurrency': 1,
        'prompt_sha256': {k: review.sha(v.encode()) for k, v in prompts.items()},
        'runner_sha256': review.sha(Path(__file__).read_bytes()),
        'reviewer_sha256': review.sha(Path(review.__file__).read_bytes())})
    rows = []
    for i, (eid, node, historical) in enumerate(SAMPLES):
        result_path = next((Path(cohort[eid]['source']) / 'run/cases').glob('*/result.json'))
        folder = result_path.parent
        meta = read(folder / (node + '.request.json'))
        assert read(folder / (node + '.response.json'))['answer']['verdict'] == historical
        fields = ('mode', 'previous_id', 'current_id', 'previous_frame', 'current_frame', 'instruction_en',
                  'prior_semantic_progress', 'coverage', 'images')
        request = {k: meta[k] for k in fields}
        assert request['mode'] == 'segment' and meta['prompt_sha256'] == review.sha(original.encode())
        versions = ('short', 'original') if i % 2 else ('original', 'short')
        for version in versions:
            dest = OUT / eid / version
            before = counters(opener)
            while before['num_requests_running'] or before['num_requests_waiting']:
                time.sleep(2)
                before = counters(opener)
            sent, response = review.call_model(request, ROOT, 'LOCAL-VLLM-NO-AUTH', prompts[version],
                meta['settings'], dest, api_base='http://127.0.0.1:49049/v1',
                validate_answer=validate_short if version == 'short' else review.validate)
            after = counters(opener)
            if version == 'original' and sent['request_sha256'] != meta['request_sha256']:
                raise RuntimeError('Replay payload differs from archived original')
            usage = response.get('response', {}).get('usage', {})
            answer = response.get('answer', {})
            progress = answer.get('semantic_progress')
            isolated = after['request_success_total'] - before['request_success_total'] == 1
            row = {'case': folder.name, 'episode': eid, 'A': request['previous_frame'], 'B': request['current_frame'],
                   'version': version, 'historical': historical, 'verdict': answer.get('verdict'),
                   'progress_zh': progress.get('zh') if isinstance(progress, dict) else progress,
                   'seconds': response['elapsed_seconds'], 'http': response.get('http_status'), 'status': response['status'],
                   'input_tokens': usage.get('prompt_tokens'), 'output_tokens': usage.get('completion_tokens'),
                   'finished': response['completed_at'], 'error': response.get('error'),
                   'metrics': {k: round(after[k] - before[k], 6) for k in METRICS[3:]} if isolated else None}
            rows.append(row)
            review.save(OUT / 'calls.json', rows)
            print(json.dumps(row, ensure_ascii=False), flush=True)
            if 'response' not in response:
                raise RuntimeError(response.get('error', 'Missing model response'))


if __name__ == '__main__':
    main()
