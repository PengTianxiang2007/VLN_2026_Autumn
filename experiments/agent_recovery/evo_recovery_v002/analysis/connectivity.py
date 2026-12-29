"""Restrict reference-route continuation statements to cases with reachable goals."""
from functools import lru_cache
import csv
from hashlib import sha256
from pathlib import Path


@lru_cache(None)
def endpoints():
    path=Path(__file__).resolve().parents[1]/'rxr_metrics/endpoints.csv'
    assert sha256(path.read_bytes()).hexdigest()=='3cd545e3f7318c70edbf9fa2462a01926d0b1e84ee185f43614573bad37a8bb3'
    with path.open() as src:
        result={(r['scene'],r['eid']):int(r['connected']) for r in csv.DictReader(src)}
    assert len(result)==100 and sum(result.values())==95
    return result


def connected(row):
    return row['block']!='rxr' or bool(endpoints()[row['scene'],row['eid']])
