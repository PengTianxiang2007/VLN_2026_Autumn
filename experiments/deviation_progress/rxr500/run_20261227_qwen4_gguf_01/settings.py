"""Reuse the frozen FP8 replay and score code with separate results and weights."""
from pathlib import Path
import sys

from llama_backend import HERE, ROOT, BASE, OUT, FP8, FP8_OUT, MODEL, CACHE, VENV, BIN, PART1, PROJ

# Each job is a fresh Python process. Bind paths before importing the shared Case and scorer.
sys.path.insert(0, str(FP8))
import prepare
prepare.HERE, prepare.OUT = HERE, OUT
import replay
replay.MODEL = MODEL
from replay import Case, digest, inputs, jobs, load, save, utc

def verify():
    assert replay.OUT == OUT and replay.HERE == HERE and OUT != FP8_OUT
    assert digest(HERE/'inputs.sha.json') == digest(FP8/'inputs.sha.json')
    files = {x['Path']: x for x in load(CACHE/'snapshot.json')['Data']['Files']}
    second = PART1.with_name(PART1.name.replace('00001-of', '00002-of'))
    names = [str(p.relative_to(MODEL)) for p in [PART1, second, PROJ]]
    assert (CACHE/'verified.sha256').read_text().splitlines() == [
        files[k]['Sha256'] + '  ' + k for k in names]
    assert all((MODEL/k).stat().st_size == files[k]['Size'] for k in names)
    assert sum(files[k]['Size'] for k in names) == 36087409184
    assert BIN.is_file()
    tasks = inputs()
    assert len(tasks) == 500 and len(list(jobs(tasks))) == 1000
    return tasks
