"""Development only. Verify live scheduling and bank writes against the frozen replay."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
import hashlib
import os
import json
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
OUT = ROOT/'outputs/agent_recovery/evo_recovery_v001'/HERE.name
from core.evo_recovery import ACTIONS, structured_replay
from core.evo_recovery.m192_online import LiveMonitor
from core.evo_recovery.m192_memory import history, junctions
from core.evo_recovery.memory import save


def key(trace, job, frames, data, system, fmt):
    digest = hashlib.sha256(json.dumps([job, frames, data, system, fmt], ensure_ascii=False).encode())
    for f in frames:
        digest.update(hashlib.sha256(trace.image(f).read_bytes()).digest())
    return digest.hexdigest()


class Reuse:
    """Shared-prefix development comparisons only. No score, episode ID or future key."""
    def __init__(self, reader):
        self.reader = reader

    def __call__(self, t, job, frames, data, system, **fmt):
        common={'h8':('h7-answers',),'h9':('h9-answers','h4-answers'),'hidden':('h4-answers',)}.get(os.getenv('M192_TRIAL'),())
        if common or job in ('initial','segment','stop','approach'):
            address = key(t,job,frames,data,system,fmt)
            for bank in (*common, 'same_query'):
                p=OUT/bank/(address+'.json')
                if not p.is_file():
                    continue
                record = json.loads(p.read_bytes())
                assert record['frames']==frames and record['data']==data
                t.event('inference', job=job, elapsed=0., frame=t.frame, cached=address,
                        frames=frames, data=data, answer=record['answer'])
                return record
        return self.reader(t,job,frames,data,system,**fmt)


def verify(folder, ref):
    raw = list(map(json.loads,(ref/'requests.jsonl').read_text().splitlines()))
    src = iter(part for row in raw for part in row.get('parts', [row]))
    dst = []
    def ask(t,job,frames,data,system,**fmt):
        row = next(src)
        assert row['frames']==frames and row['data']==data and max(frames)<=t.frame
        dst.append((key(t,job,frames,data,system,fmt),row))
        return row
    trace = SimpleNamespace(frame=0, rows=[], image=lambda i:folder/'rgb'/f'{i:04d}.png',
                            event=lambda *a,**kw:None)
    ref_bank = json.loads((ref/'result.json').read_bytes())['memory']
    online = LiveMonitor(trace,ref_bank['progress']['instruction'],ask)
    for row in map(json.loads,(folder/'events.jsonl').read_text().splitlines()):
        if row['kind']=='observation':
            trace.rows.append(row)
            trace.frame = row['frame']
        if row['kind']=='proposal' and online.check(row['plan']):
            break
    assert next(src,None) is None
    for r in history(online.memory):
        assert r.pop('observed_at')==r.pop('decided_at')==r['end']
        assert not r.pop('during_recovery')
    assert history(online.memory)==history(ref_bank), folder
    assert junctions(online.memory)==junctions(ref_bank), folder
    assert online.memory['progress']==ref_bank['progress'], folder
    for address,r in dst:
        dest=OUT/'same_query'/(address+'.json')
        if not dest.exists():
            save(dest,r)
    return len(dst)


def native_folder(expert, eid):
    candidates = [OUT/(run+'-'+expert)/('episode-'+eid) for run in ('native','native-r2')]
    ready = [d for d in candidates if (d/'result.json').is_file()]
    if len(ready)>1:
        raise RuntimeError(f'Duplicate original {eid}')
    return ready[0] if ready else None


def create(job):
    expert,eid,port = job
    folder=native_folder(expert,eid)
    ref=OUT/'frozen'/(expert+'-'+eid)
    if (ref/'validated.json').exists():
        return
    events=list(map(json.loads,(folder/'events.jsonl').read_text().splitlines()))
    actions=[ACTIONS.index(r['executed']) for r in events if r['kind']=='observation' and r['frame']]
    instruction=next(e['plan']['instruction'] for e in events if e['kind']=='proposal')
    if not (ref/'result.json').exists():
        if ref.exists():
            ref.rename(ref.with_name(ref.name+'.incomplete-'+str(time.time_ns())))
        structured_replay.evaluate((instruction,actions,folder/'rgb'),expert,port,ref,until_first=True,version='M192')
    n=verify(folder,ref)
    first=json.loads((ref/'result.json').read_bytes())['first']
    save(ref/'validated.json',dict(verified_requests=n,alarm=first and first['end']))
    print(expert,eid,n,first and first['end'],flush=True)


if __name__=='__main__':
    assert sys.argv[1] in ('pilot','expand')
    (OUT/'same_query').mkdir(exist_ok=True)
    ids=(HERE/(sys.argv[1]+'.txt')).read_text().split()
    port=int((OUT/sys.argv[2]/'port').read_text())
    jobs=[(expert,i,port) for i in ids for expert in ('asenavln','streamvln')
          if native_folder(expert,i)]
    with ThreadPoolExecutor(3) as pool:
        results=[pool.submit(create,j) for j in jobs]
        failed=[(job,str(r.exception())) for job,r in zip(jobs,results) if r.exception()]
        if failed:
            raise RuntimeError(failed)
