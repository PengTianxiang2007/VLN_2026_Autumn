"""Immutable replay inputs. Only the viewer sees both conditions and the scene geometry."""
import csv,json,os
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
DEST=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
RUN=DEST.parents[1]
R2=RUN.parent/'run_20261218_native_repeat_01/round2'
MESH=ROOT/'backbone/streamvln/data/scene_datasets'
ASSETS=Path(os.environ.get('VLN_RESOURCE_ROOT',str(ROOT.parents[2]/'resources')))/'assets/StreamVLN/opennav100'
SITE=DEST/'site'
def read(f):
    return json.loads(f.read_bytes())
def dump(f,x):
    f.write_text(json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False))
def pair(key):
    return [RUN/'episodes'/('episode-'+key),R2/('episode-'+key)]
def events(d):
    return list(map(json.loads,(d/'events.jsonl').read_text().splitlines()))
def select():
    a=list(csv.DictReader((RUN/'paired.csv').open()))
    assert len(a)==len({r['episode'] for r in a})==100
    rows=[r for r in a if int(r['interventions'])]
    assert len(rows)==36 and sum(int(r['external'])>0 for r in rows)==9
    assert sum(int(r['interventions']) for r in rows)==81
    for r in rows:
        assert r['seed']=='100' and r['prefix_match']=='1'
        for d,key in zip(pair(r['episode']),['after','before']):
            b=read(d/'result.json')
            assert b['seed']==100 and b['success']==int(r[key]) and b['episode_id']==r['episode']
    return rows
