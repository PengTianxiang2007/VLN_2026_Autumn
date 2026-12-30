"""Inputs for the map-only V3-B paired export. No camera captures are read."""
import csv, hashlib, json, os
from pathlib import Path
from functools import lru_cache

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
DEST=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
RUN=DEST.parents[1]
SITE=DEST/'site'
GROUP=HERE.parents[1]
MDW=ROOT/'outputs/deviation_progress/rxr500/run_20261217_spatial_02/rgb'
MESH=ROOT/'backbone/streamvln/data/scene_datasets'
ASSETS=Path(os.environ.get('VLN_RESOURCE_ROOT',str(ROOT.parents[2]/'resources')))/'assets/StreamVLN'
OPEN=ROOT/'outputs/reproduction/asenavln_opennav100/run_20261212_01'
GROUPS={'stream_open100':50,'stream_rxr150':70,'asena_open100':30,'asena_rxr150':50}
def read(f):return json.loads(f.read_bytes())
def dump(f,x):f.write_text(json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False))
def lines(f):
    with f.open() as stream:
        for line in stream:
            if line.strip():yield json.loads(line)

def select():
    rows=[]
    for g,n in GROUPS.items():
        code=''.join(k[0] for k in g.split('_'))
        with (GROUP/g/'paired.csv').open() as f: pool=list(csv.DictReader(f))
        assert len(pool)==len({r['episode'] for r in pool})== (100 if 'open' in g else 150)
        chosen=[];controls=[]
        for r in pool:
            assert r['seed']=='100'
            key=code+'-'+r['episode']
            what=('intervention' if int(r['takeovers']) else 'changed' if r['before']!=r['success'] else 'released' if int(r['alarms']) else '')
            if what:
                (controls if what=='released' else chosen).append(dict(uid=key,group=g,category=what,**r))
        controls.sort(key=lambda r:hashlib.sha256(r['uid'].encode()).digest())
        assert len(chosen)<=n<=len(chosen)+len(controls)
        rows+=chosen+controls[:n-len(chosen)]
    assert len(rows)==len({r['uid'] for r in rows})==200
    assert [sum(r['category']==k for r in rows) for k in ('intervention','changed','released')]==[146,21,33]
    return rows

@lru_cache(None)
def native(g):return read(GROUP/g/'native.json')['episodes']
@lru_cache(None)
def asena():return {str(r['episode_id']):r for r in lines(OPEN/'result.json')}

def observed(d):
    return [e for e in lines(d/'events.jsonl') if e['kind']=='observation']

def original(r,cur):
    g,i=r['group'],r['episode']
    ref=native(g)[i]
    assert ref['scene']==cur['scene'] and int(ref['success'])==int(r['before']) and abs(ref['spl']-float(r['base_spl']))<1e-6
    if g=='stream_open100':
        d=ROOT/'outputs/agent_recovery/evo_recovery_v001/run_20261218_native_repeat_01/round2'/('episode-'+i)
        data=read(d/'result.json')
        assert data['seed']==100 and data['scene']==cur['scene'] and data['instruction'].split()==cur['instruction'].split()
        assert data['success']==ref['success'] and abs(data['spl']-ref['spl'])<1e-6
        return observed(d)
    if g=='asena_open100':
        rec=asena()[i]
        assert rec['seed']==100 and int(rec['success'])==int(r['before']) and abs(rec['spl']-ref['spl'])<1e-6
        trace=list(lines(OPEN/rec['capture']/'trace.jsonl'))
        actions=[p['action_id'] for p in trace]
        assert len(actions)==int(rec['steps'])+1
    else:
        tag=ref['mdw_tag'][2:]
        rec=read(MDW/(tag+'.json'))
        assert rec['key']==tag and i in Path(rec['capture']).parts and rec['instruction'].split()==cur['instruction'].split()
        actions=[None]+rec['actions']
    obs=[]
    for j,a in enumerate(actions):
        act=None if a is None else ['stop','forward','left','right'][a]
        e=dict(frame=j,executed=act,actor='expert' if j else 'start')
        if g=='asena_open100':e['native_xyz']=trace[j]['pose']['xyz']
        obs.append(e)
    return obs

if __name__=='__main__':
    rows=select()
    with (HERE/'selection.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader();writer.writerows(rows)
