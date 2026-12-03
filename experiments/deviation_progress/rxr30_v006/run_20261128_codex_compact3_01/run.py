"""Run the two-field Codex reviewer on three frozen RxR episodes in series."""
from pathlib import Path
import json
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from core.codex_client import now, save, sha256
from core.codex_serial_guard import BoundedSession
from scripts import run_rxr10_checkpoint_review as baseline

OUT = ROOT / 'outputs' / HERE.relative_to(ROOT / 'experiments')
SAMPLE = ('1504', '6858', '7076')
CANDIDATE = (HERE / 'checkpoint_output_en.txt').read_text().strip()
SEGMENT = (HERE / 'deviation_output_en.txt').read_text().strip()


def object_schema(**fields):
    return {'type': 'object', 'properties': fields, 'required': list(fields), 'additionalProperties': False}


CANDIDATE_SCHEMA = object_schema(
    eligibility={'type': 'string', 'enum': ['eligible', 'not_eligible']},
    relation={'type': 'string', 'enum': ['same', 'different', 'not_compared']})
SEGMENT_SCHEMA = object_schema(
    verdict={'type': 'string', 'enum': ['consistent', 'deviated']},
    semantic_progress={'type': ['string', 'null']})


def replace_output(prompt, marker, replacement):
    prefix, match, tail = prompt.partition(marker)
    if not match:
        raise ValueError('Original output contract is missing')
    _, newline, attachments = tail.partition('\n')
    return prefix + replacement + newline + attachments


def checkpoint_answer(raw, previous):
    if not isinstance(raw, dict) or set(raw) != {'eligibility', 'relation'}:
        raise ValueError('Expected the two checkpoint fields')
    if raw['eligibility'] not in ('eligible', 'not_eligible'):
        raise ValueError('Invalid eligibility')
    allowed = ('same', 'different') if previous and raw['eligibility'] == 'eligible' else ('not_compared',)
    if raw['relation'] not in allowed:
        raise ValueError('Relation conflicts with eligibility or previous checkpoint')
    return raw


def segment_answer(raw, initialization):
    if not isinstance(raw, dict) or set(raw) != {'verdict', 'semantic_progress'}:
        raise ValueError('Expected the two route review fields')
    progress = raw['semantic_progress']
    if raw['verdict'] == 'consistent':
        if not isinstance(progress, str) or not progress.strip():
            raise ValueError('Missing Chinese progress')
        import re
        parts = re.split(r'(已完成|当前|待执行|未决)\s*[:：]', progress.strip())
        if parts[0] or parts[1::2] not in (['已完成','当前','待执行'], ['已完成','当前','待执行','未决']) or not all(p.strip() for p in parts[2::2]):
            raise ValueError('Missing or empty Chinese progress sections')
    elif initialization or raw['verdict'] != 'deviated' or progress is not None:
        raise ValueError('Invalid deviation or progress')
    return raw


class CompactSession(BoundedSession):
    def ask_checked(self, validate, prompt, images, schema, *, label, metadata):
        if 'eligibility' in schema['properties']:
            prompt = replace_output(prompt, 'Return the JSON object required by the output schema.', CANDIDATE)
            schema = CANDIDATE_SCHEMA
            def validate(raw):
                return checkpoint_answer(raw, metadata['previous_id'])
        elif 'verdict' in schema['properties']:
            prompt = replace_output(prompt, 'Return the nine fields defined by the JSON schema.', SEGMENT)
            schema = SEGMENT_SCHEMA
            def validate(raw):
                return segment_answer(raw, metadata['mode'] == 'initialization')
        return super().ask_checked(validate, prompt, images, schema, label=label, metadata=metadata)


def run():
    manifest = baseline.read(baseline.OUT / 'manifest.json')
    OUT.mkdir(parents=True, exist_ok=False)
    sources = [Path(__file__).resolve(), HERE/'checkpoint_output_en.txt', HERE/'deviation_output_en.txt',
               Path(baseline.__file__), ROOT/'core/codex_checkpoint_review.py', ROOT/'core/codex_deviation_review.py',
               ROOT/'core/codex_client.py', ROOT/'core/codex_serial_guard.py', ROOT/'core/codex_node_dedup.py',
               ROOT/'core/codex_checkpoint_candidate_v006_1_en.txt', ROOT/'core/codex_checkpoint_initialization_en.txt',
               ROOT/'experiments/deviation_progress/codex_memory_v001/prompt_en.txt']
    for p in sources:
        target = OUT/'source'/p.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, target)
    config = baseline.CONFIG
    save(OUT/'plan.json', dict(created=now(), model=config.model, effort=config.reasoning_effort,
         proxy=config.proxy_url, binary=config.binary, home=config.home, ids=SAMPLE,
         original_run=str(baseline.OUT), sample_seed=manifest['seed'],
         git=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
         source_sha256={str(p.relative_to(ROOT)):sha256(p) for p in sources}))
    save(OUT/'samples.json', {eid:manifest['cases'][eid] for eid in SAMPLE})
    for eid in SAMPLE:
        save(OUT/'status.json', dict(phase='running', episode=eid, utc=now()))
        folder = OUT / eid
        folder.mkdir()
        try:
            baseline.review_episode(eid, manifest, folder, config, session_class=CompactSession)
        except Exception as exc:
            save(OUT/'status.json', dict(phase='error', episode=eid, error=str(exc), utc=now()))
            raise
        print('completed episode', eid, flush=True)
    save(OUT/'status.json', dict(phase='complete', ids=SAMPLE, utc=now()))


if __name__ == '__main__':
    run()
