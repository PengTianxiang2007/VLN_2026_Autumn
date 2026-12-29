"""Verify native and historical rows, with no writes to historic runs."""
import csv
import json
from pathlib import Path
from statistics import mean
from concurrent.futures import ThreadPoolExecutor
from collections import Counter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OLD = ROOT/'outputs/agent_recovery/evo_recovery_v001'
SPLIT = HERE.parent/'evo_recovery_v001/run_20261218_m192_01'

def read(p): return json.loads(p.read_bytes())
def ids(name): return (SPLIT/(name+'.txt')).read_text().split()

def stat(rows):
    if not rows: return {'n':0}
    return dict(n=len(rows),s=sum(r['success'] for r in rows),sr=mean(r['success'] for r in rows),
                spl=mean(r['spl'] for r in rows),steps=mean(r['steps'] for r in rows))

def collect(name, folder, require_marker):
    def one(p):
        if require_marker:
            if not (p/'scored.json').is_file(): return
            assert str(read(p/'scored.json')['id'])==p.name[8:]
        if not (p/'result.json').is_file(): return
        r=read(p/'result.json')
        assert p.name=='episode-'+r['episode_id'] and (r['seed'],r['budget'],r['expert'])==(100,500,'streamvln')
        assert r['success'] in (0,1) and 0<=r['spl']<=r['success']
        return r
    with ThreadPoolExecutor(4) as pool:
        rows=[r for r in pool.map(one,folder.glob('episode-*')) if r]
    print(name,stat(rows),flush=True)
    assert len(set(r['episode_id'] for r in rows))==len(rows)
    return {r['episode_id']:r for r in rows}

def run():
    dev,confirm=ids('development'),ids('confirm')
    assert len(dev)==len(confirm)==50 and len(set(dev+confirm))==100
    sets={'development':dev,'confirm':confirm,'all':dev+confirm}
    src={'R2':'run_20261218_native_repeat_01/round2','R3':'run_20261218_native_repeat_01/native3',
         'G0':'run_20261222_rsi50_01/G0/episodes','V2':'run_20261218_sol_opennav100_01/episodes',
         'Direct':'run_20261219_stream_direct_opennav100_01/episodes','T2':'run_20261219_stream_three_full_01/episodes'}
    out,records={},[]
    for name,folder in src.items():
        data=collect(name, OLD/folder,name not in ('R2','R3'))
        if name=='R2': base=data
        if name=='G0':
            assert set(data)<=set(dev)
        else: assert set(data)==set(dev+confirm)
        for eid,r in data.items():
            ref=base[eid]
            assert all(r[k]==ref[k] for k in ('seed','budget','expert','episode_id','instruction','scene'))
            if name=='R3': assert all(r[k]==ref[k] for k in ('success','spl','steps'))
            records.append(dict(name=name,split='development' if eid in dev else 'confirm',eid=eid,seed=r['seed'],
                           scene=r['scene'],base=ref['success'],base_spl=ref['spl'],success=r['success'],
                           spl=r['spl'],steps=r['steps'],moves=r['external_moves'],takeovers=r['takeovers'],
                           alarms=len(r['decisions'])))
        groups={}
        for group,seq in sets.items():
            use=[i for i in seq if i in data]
            groups[group]=dict(native=stat([base[i] for i in use]),current=stat([data[i] for i in use]),
                gained=sum(data[i]['success']>base[i]['success'] for i in use),
                lost=sum(data[i]['success']<base[i]['success'] for i in use))
        out[name]=dict(source=folder,groups=groups,missing=sorted(set(dev if name=='G0' else dev+confirm)-set(data)))
    (HERE/'history_summary.json').write_text(json.dumps(out,indent=2)+'\n')
    with (HERE/'history.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,records[0].keys()); w.writeheader(); w.writerows(records)

if __name__=='__main__': run()
