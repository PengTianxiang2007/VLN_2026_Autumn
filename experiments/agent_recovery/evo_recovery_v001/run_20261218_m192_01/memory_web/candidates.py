"""Read the original, passive M192 recordings only. Never feed evaluator data to the controller."""
from pathlib import Path
from collections import Counter
import csv, json,sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
ORIGIN='run_20261217_memory_04'
BASE=ROOT/'experiments/deviation_progress/rxr500'/ORIGIN
OLD=ROOT/'outputs/deviation_progress/rxr500'/ORIGIN
DEST=ROOT/'outputs/agent_recovery/evo_recovery_v001'/HERE.parent.name/HERE.name
sys.path.insert(0,str(BASE))
from cohort_night import panel
from core.evo_recovery.m192_memory import history
def read(p):return json.loads(p.read_bytes())
def sources():
    scope=set((HERE.parent/'development.txt').read_text().split())
    raw={k:c for g,k,c in panel('confirm') if k.split('-')[-1] in scope}
    scores={r['key']:r for r in csv.DictReader(open(OLD/'confirm_M192_scored.csv')) if r['key'] in raw}
    assert len(raw)==len(scores)==100
    return raw,scores
def record(key,raw,sc):
    c=raw[key]; score=sc[key];folder=ROOT/c['capture']
    e=read(folder/'episode.json'); path=list(map(json.loads,(folder/'trace.jsonl').read_text().splitlines()))
    assert e['instruction'].strip()==c['instruction'].strip()
    assert list(r['action_id'] for r in path[1:])==c['actions']
    assert all(t['step']==i for i,t in enumerate(path))
    data=OLD/'M192_confirm'/('open_'+key)
    mem=read(data/'result.json')['memory'];qs=list(map(json.loads,(data/'requests.jsonl').read_text().splitlines()))
    assert len(qs)==len(history(mem))
    return c,score,folder,e,path,mem,qs

if __name__=='__main__':
 raw,scores=sources()
 for k,sc in scores.items():
    if int(sc['actions'])>150 or not (int(sc['forks']) or int(sc['success'])==0 and int(sc['alarm'])==0):continue
    c,s,f,e,p,m,q=record(k,raw,scores)
    yy=[r['pose']['xyz'][1] for r in p]+[r[1] for r in e['reference_locations']]
    print(k.replace('streamvln-','S').replace('asena-','A'),s['success']+s['alarm'],s['forks']+'/'+s['choices'],s['proof']+'/'+s['goals'],f'{max(yy)-min(yy):.1f}',c['instruction'][:66])
