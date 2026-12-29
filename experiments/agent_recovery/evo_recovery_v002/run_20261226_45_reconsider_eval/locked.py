"""The validation manifest is shared with 36. No outcome is needed to generate a decision."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
STATIC=HERE.parent/'run_20261226_36_frozen'
TRAIN=HERE.parent/'run_20261226_44_reconsider'
sys.path[:0]=[str(ROOT),str(HERE.parent),str(TRAIN),str(STATIC)]
import learn_release as train
import fixed as controls
from fixed import rows,SPLITS,MANIFEST
from scripts.evo_workers import digest
from scripts.evo_episodes import read
from core.evo_reconsider.policy import choose, pooled
from core.evo_continuation.episode import hash_json

REFS=['native','clear','arrival']


def folder(stage,e):
    return OUT/stage/'episodes'/('episode-'+e)


def bank(audit=False):
    if audit:
        from report_release import certify
        cert=certify()
        assert cert[-1]['digest']==digest(train.checkpoint(train.K))
    assert not {v['scene'] for v in train.rows()} & {v['scene'] for v in rows()}
    return read(train.checkpoint(train.K))
