"""Paths and immutable source identities for one offline alarm cohort."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
OUT = ROOT / 'outputs' / HERE.relative_to(ROOT/'experiments')
RXR = ROOT/'experiments/deviation_progress/rxr500'
MDW = RXR/'run_20261228_qwen4_detailed_01'
GGUF = RXR/'run_20261227_qwen4_gguf_01'
ARCHIVE = ROOT/'outputs/deviation_progress/rxr500'
MODEL, EFFORT = 'gpt-6.2-sol', 'high'


def utc():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f'.{path.name}.{os.getpid()}.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=1)+'\n')
    tmp.replace(path)
