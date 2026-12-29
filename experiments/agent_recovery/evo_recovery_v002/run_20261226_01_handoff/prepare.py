"""Freeze a physical handoff corpus. Never copy terminal outcomes to the replay worker."""
import hashlib
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
OLD = OUT.parent.parent/'evo_recovery_v001'
SOURCES = {'direct': 'run_20261219_stream_direct_opennav100_01',
           'v2': 'run_20261218_sol_opennav100_01'}
BASE = OLD/'run_20261218_native_repeat_01/round2'
FORMAT = ('stop','forward','left','right')

def read(p):
    return json.loads(p.read_bytes())

def extract(pair):
    src, ep = pair
    tag = read(ep/'scored.json')
    r = read(ep/'result.json')
    eid = r['episode_id']
    assert (str(tag['id']), ep.name, r['seed'],r['budget'], r['expert']) == (eid,'episode-'+eid,100,500,'streamvln')
    if not r['external_moves']:
        return None
    i, d = next((i,d) for i,d in enumerate(r['decisions']) if d['moves'])
    history = [dict(at=p['handoff_at'], text=p['expert_input']['instruction'])
               for p in r['decisions'][:i] if p['option']!='A']
    h = d['handoff_at']
    t = d['effective_at']
    assert 0 <= t < h < 500 and h == t+len(d['moves']) and not d['expert_input']['history']
    acts = []
    with (ep/'events.jsonl').open() as f:
        for line in f:
            a = json.loads(line)
            if a['kind']=='observation' and a['frame']:
                assert a['frame']==len(acts)+1 and (a['actor']=='external')==(a['frame']>t)
                acts.append(FORMAT.index(a['executed']))
                if len(acts)==h:
                    break
    assert 0 not in acts and acts[t:]==[FORMAT.index(m['action']) for m in d['moves']]
    assert len(acts)==h and d['discarded']
    return dict(src=src, eid=eid, scene=r['scene'], original=r['instruction'],
                actions=acts, t=t, h=h, earlier=history, discarded=d['discarded'],
                residual=d['expert_input']['instruction'], source=str(ep.relative_to(ROOT)),
                recorded_rgb_sha256=hashlib.sha256((ep/'rgb'/f'{h:04d}.png').read_bytes()).hexdigest())

def main():
    queues = {k: sorted((OLD/v/'episodes').glob('episode-*')) for k,v in SOURCES.items()}
    assert all(len(x)==100 for x in queues.values())
    with ThreadPoolExecutor(8) as pool:
        records=[x for x in pool.map(extract, ((k,p) for k,paths in queues.items() for p in paths)) if x]
    assert {k:sum(v['src']==k for v in records) for k in queues}=={'direct':45,'v2':29}
    assert len({(x['src'], x['eid']) for x in records})==len(records)
    records.sort(key=lambda x: (x['scene'],int(x['eid']),x['src']))
    OUT.mkdir(parents=True,exist_ok=True)
    dest=OUT/'prefixes.json'
    data=json.dumps(records,ensure_ascii=False,indent=1)+'\n'
    if dest.exists():
        assert data==dest.read_text()
    else:
        with dest.open('x') as f: f.write(data)
    lines=['source,episode,scene,t,h,actions,prior_rewrites,pending_stop,text_unchanged']
    for r in records:
        lines.append(','.join(map(str,[r['src'],r['eid'],r['scene'],r['t'],r['h'],r['h']-r['t'],
                                      len(r['earlier']),int(r['discarded'][0]=='stop'),
                                      int(r['residual'].strip()==r['original'].strip())])))
    (HERE/'manifest.csv').write_text('\n'.join(lines)+'\n')
    print(len(records),len(set(x['eid'] for x in records)), hashlib.sha256(data.encode()).hexdigest())

if __name__=='__main__':
    main()
