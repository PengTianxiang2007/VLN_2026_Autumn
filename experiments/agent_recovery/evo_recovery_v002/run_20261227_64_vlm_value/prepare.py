"""One-way extraction of M192 responses for the pre-treatment path.

No terminal measurement, decision, post-alarm answer, or ground-truth geometry is
written into the request tape. The worker checks the incoming query before use.
"""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json, sys, csv, os

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
PRIOR=OUT.parent.parent/'evo_recovery_v001'
D=PRIOR/'run_20261218_sol_opennav100_01'
A=PRIOR/'run_20261218_native_repeat_01'/'round2'
MANIFEST=ROOT.parents[2]/'resources/assets/StreamVLN/opennav100/episodes.json'
EVAL=ROOT/'backbone/streamvln/streamvln/streamvln_eval_rxr.py'
ARCHIVED=BASE.parent/'evo_recovery_v001'/D.name

def read(p):return json.loads(p.read_bytes())
def events(p):return [json.loads(r) for r in (p/'events.jsonl').read_bytes().splitlines()]
def sha(p):return sha256(p.read_bytes()).hexdigest()
def object_id(x):
    return sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()).hexdigest()
def write(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():
        assert read(p)==json.loads(json.dumps(x)),f'Attempt to modify committed data {p}'
        return
    t=p.with_suffix(f'.{os.getpid()}.part')
    t.write_text(json.dumps(x,ensure_ascii=False,allow_nan=False,indent=1)+'\n')
    t.replace(p)

def native_proposals(ev):
    return {r['frame']:r['plan'] for r in ev if r['kind']=='proposal' and r['option']=='native'}

def validate():
    m=read(D/'launch.json')
    assert all(sha(ROOT/k)==v and sha(D/'source'/k)==v for k,v in m['source'].items())
    assert m['manifest_sha256']==sha(MANIFEST) and m['evaluator_sha256']==sha(EVAL)
    assert [m[k] for k in ('expert','seed','supervisor','monitor','monitor_seed','benchmark','mode','budget','max_interventions','max_moves','rsi')]==[
      'streamvln',100,'Qwen3.8-27B-FP8','M192',2,'opennav100','online',500,3,24,False]
    assert m['model']=='gpt-6.2-sol' and m['effort']=='high' and m['supervision_after_handoff']
    assert m['ids']==read(A.parent/'launch.json')['ids']==(ARCHIVED/'episodes.txt').read_text().split()
    assert len(m['ids'])==len(set(m['ids']))==100
    return m

def build(e):
    name='episode-'+e
    p,d=A/name,D/'episodes'/name
    a,z=[read(u/'result.json') for u in (p,d)]
    assert read(d/'scored.json')['id']==e
    assert a['episode_id']==z['episode_id']==e
    assert all(a[k]==z[k] for k in ['instruction','scene','expert','budget','seed'])
    assert a['mode']=='native' and z['mode']=='online' and not z['branch']
    assert a['expert']=='streamvln' and a['seed']==100 and a['budget']==500
    assert a['takeovers']==0 and z['takeovers']<=3
    assert all(len(b['moves'])<=24 and b['next_actor']=='expert' for b in z['decisions'])
    n,v=events(p),events(d)
    q=[];reviews=[];cut=None
    for r in v:
        k=r['kind']
        if k=='inference':
            assert r['job'] in ('initial','segment','stop','approach') and 'cached' not in r
            q.append({k:r[k] for k in ('job','frame','frames','data','answer')})
        if k=='review':
            assert not r['during_recovery']
            reviews.append(object_id({k:t for k,t in r.items() if k not in ('kind','seconds')}))
            if r['alarm']:
                cut=r['end']
                break
        assert k not in ('takeover','adopt','decision')
    assert bool(z['decisions'])==(cut is not None)
    if cut is None:
        assert z['steps']==a['steps'] and a['success']==z['success'] and abs(a['spl']-z['spl'])<1e-7
    else:
        assert cut==z['decisions'][0]['effective_at']<a['steps']
    last=cut if cut is not None else a['steps']
    pa,pd=map(native_proposals,[n,v])
    obs,ref=[[r for r in ev if r['kind']=='observation'] for ev in (n,v)]
    assert len(obs)==a['steps']+1 and len(ref)==z['steps']+1
    digests=[];plans=[]
    for i in range(last+1):
        x,y=obs[i],ref[i]
        assert x['frame']==i and y['frame']==i
        assert x['actor']==y['actor']==('start' if not i else 'expert')
        assert x['executed']==y['executed'] and x['budget']==y['budget']==500-i
        h=sha(p/x['observation_ref'])
        assert h==sha(d/y['observation_ref']), (e,i,'different RGB in A/D')
        digests.append(object_id([i,y['actor'],y['executed'],y['budget'],h]))
        if i<last or cut is not None:
            assert pa[i]==pd[i], (e,i,'different pending action in A/D')
            plans.append(object_id(pd[i]))
    assert q and all(r['frame']<=last and max(r['frames'])<=r['frame'] for r in q)
    tape=dict(images=digests,proposals=plans,requests=q,reviews=reviews,
              prefix=z['decisions'][0]['prefix'] if cut is not None else None)
    path=OUT/'tapes'/(e+'.json')
    write(path,tape)
    return dict(eid=e,seed=a['seed'],scene=a['scene'],frames=len(digests),proposals=len(plans),
           requests=len(q),reviews=len(reviews),alarm=cut,sha=sha(path),
           a_result=sha(p/'result.json'),d_result=sha(d/'result.json'),
           a_events=sha(p/'events.jsonl'),d_events=sha(d/'events.jsonl'))

def main():
    m=validate()
    print('Verified V2 launch, sources, R2 and manifest.',flush=True)
    data=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for w in pool.map(build,m['ids']):
            data.append(w)
            if len(data)%10==0:print('verified prefixes',len(data),flush=True)
    md=dict(tapes={r['eid']:r['sha'] for r in data},ids=m['ids'],
            launch=sha(D/'launch.json'),manifest=sha(MANIFEST),eval=sha(EVAL))
    write(OUT/'common.json',md)
    write(HERE/'sources.json',dict(rows=data,common=sha(OUT/'common.json'),
           v2_path=str(D.relative_to(ROOT)),native_path=str(A.relative_to(ROOT)),
           source_files={str(f.relative_to(ROOT)):sha(f) for f in
                (D/'launch.json',A.parent/'launch.json',ARCHIVED/'paired.csv',ARCHIVED/'frozen.sha256')}))
    print({k:sum(r[k] for r in data) for k in ('frames','proposals','requests','reviews')})
    print('alarms',sum(r['alarm'] is not None for r in data),'common',sha(OUT/'common.json'))
if __name__=='__main__':main()
