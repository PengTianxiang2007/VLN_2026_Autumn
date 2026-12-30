"""Immutable inputs for the StreamVLN paired, post-evaluation viewer."""
import csv,json,os,hashlib
from pathlib import Path
from functools import lru_cache
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[6]
DEST=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
RUN=DEST.parents[1]
R2=ROOT/'outputs/deviation_progress/rxr500/run_20261217_spatial_02'
MESH=ROOT/'backbone/streamvln/data/scene_datasets'
ASSETS=Path(os.environ.get('VLN_RESOURCE_ROOT',str(ROOT.parents[2]/'resources')))/'assets/StreamVLN/rxr/val_unseen'
SITE=DEST/'site'
def read(f):return json.loads(f.read_bytes())
def dump(f,x):f.write_text(json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False))
def lines(f):return [json.loads(l) for l in f.read_text().splitlines()]
group=HERE.parents[1]
base=read(group/'native.json')['episodes']
allrows=list(csv.DictReader((group/'paired.csv').open()))
assert len(allrows)==len(base)==150
selected=[r for r in allrows if int(r['takeovers']) and (r['before']!=r['success'] or r['episode'] in ('5427','2021','8918','4680','7201'))]
byid={r['episode']:r for r in selected}
@lru_cache(None)
def reference(key):
    return read(R2/'rgb'/(base[key]['mdw_tag'][2:]+'.json'))
def pair(key):
    return [RUN/'episodes'/key/byid[key]['attempt'],(ROOT/reference(key)['capture']).parent]
def events(d):
    if (d/'events.jsonl').is_file():return lines(d/'events.jsonl')
    events=[]
    for e in lines(d/'trace.jsonl'):
        act=e['action_id']
        events.append(dict(kind='observation',frame=e['step'],actor='start' if act is None else 'expert',
            executed=None if act is None else ['stop','forward','left','right'][act],observation_ref=e['policy_front'],native_xyz=e['pose']['position']))
    return events
def result(d):
    r=read(d/'result.json')
    if 'metrics' in r:r.update(r['metrics'])
    return r
def select():
    assert len(byid)==len(selected)==30 and sum(int(r['success']) for r in selected)==22
    for r in selected:
        key=r['episode']
        a,b=pair(key)
        v,n=result(a),result(b)
        assert v['episode_id']==n['episode_id']==key and v['seed']==n['seed']==100
        assert v['scene']==n['scene']==base[key]['scene']
        assert v['instruction'].split()==reference(key)['instruction'].split()
        for info,win,spl in [(v,'success','spl'),(n,'before','base_spl')]:
            assert int(info['success'])==int(r[win]) and abs(info['spl']-float(r[spl]))<1e-6
    return selected
if __name__=='__main__':
    rows=select()
    with (HERE/'selection.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    print(ROOT,DEST,len(rows),sum(int(r['steps']) for r in rows),sum(int(r['takeovers']) for r in rows))
