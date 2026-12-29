"""A single policy lock, followed by a label-free completeness check for RxR F."""
import datetime,hashlib,json,sys
from pathlib import Path
from cohort_night import HERE,OUT,ROOT,panel,summary,simple
LOCK=HERE/'locked.json'
SEALED=OUT/'heldF_sealed.json'

def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()

def service_record():
    """Record reproducible settings without publishing machine-local file names."""
    from importlib.metadata import version
    proc=json.loads((OUT/'server.json').read_text())
    active=Path('/proc')/str(proc['pid'])
    args=proc['cmd']
    assert (active/'cmdline').read_bytes().decode().strip('\0').split('\0')==args
    def option(name):return args[args.index('--'+name)+1]
    template=active/'cwd'/option('chat-template')
    weights=Path(option('model'))
    return dict(python=sys.version.split()[0],
                libraries={k:version(k) for k in ('vllm','torch','xgrammar','transformers')},
                settings={k:option(k) for k in ('dtype','seed','max-model-len','max-num-seqs',
                    'max-num-batched-tokens','kv-cache-memory-bytes','cpu-offload-gb',
                    'tensor-parallel-size','limit-mm-per-prompt','mm-processor-kwargs')},
                metadata_digests={p.name:sha(p) for p in (template,weights/'config.json',
                    weights/'tokenizer_config.json',weights/'model.safetensors.index.json')})

def check(v=None):
    record=json.loads(LOCK.read_text())
    if v is not None:assert v in record['jobs']
    for name,want in record['sources'].items():
        assert sha(ROOT/name)==want,name
    return record

def lock(method,jobs):
    assert not LOCK.exists() and not SEALED.exists()
    assert {'M13-simple','M16',method}<=set(jobs)
    assert len(set(jobs))==len(jobs) and jobs[-1]==method
    assert not any(OUT.glob('*_heldF'))
    assert json.loads((HERE/'heldF_tasks.json').read_text())==[list(x) for x in summary(panel('heldF'))]
    base=ROOT/'core'/'evo_recovery'
    deploy=[base/name for name in ('__init__.py','simple.py','simple_replay.py','structured.py','structured_replay.py','arrival.py')]
    deploy.append(base.parent/'__init__.py')
    deploy+=list(base.glob('route_review*.py'))+[ROOT/'scripts/run_memory_supervision.py']
    import batch,forecast,reuse,cohorts,run_panel,trials,sources,probe,trail,inputs,evaluate_profiles
    upstream=[Path(m.__file__) for m in (cohorts,run_panel,trials,sources,probe,trail,inputs,evaluate_profiles)]
    runner=[HERE/(file+'.py') for file in ('batch','fresh_replay','reuse','cadence','holdout',
              'cohort_night','launch','service','frozen_panels','report','paired','memory_audit',
              'interval_replay','historical','trace_audit','endpoint_audit','selection_round',
              'interval_effects','stop_comparison','last_conflict','stage_confirmation',
              'pilot_results','cli_interval','latency')]
    paths=deploy+runner+upstream+list(HERE.glob('*_tasks.json'))+[HERE/'selection.md',HERE/'open_metrics.csv',HERE/'confirm_metrics.csv',HERE/'route_metadata.csv']
    settings=dict(locked=now(),method=method,jobs=jobs,holdout='RxR F',navigation_seed=100,
                  qwen_seed=2,temperature=0,model='Qwen3.8-27B-FP8',
                  serving=service_record(),
                  sources={str(f.relative_to(ROOT)):sha(f) for f in sorted(paths)})
    with LOCK.open('x') as f:json.dump(settings,f,ensure_ascii=False,indent=2)
    print('locked',sha(LOCK),method,jobs,flush=True)

def seal():
    record=check()
    data=panel('heldF')
    assert len(data)==300
    fingerprints={}
    for v in record['jobs']:
        root=OUT/(v+'_heldF')
        n=0;physical=0;verified={}
        for g,k,c in data:
            item=root/(g+'_'+k)
            result=item/'result.json';source=item/'requests.jsonl'
            log=[json.loads(x) for x in source.read_text().splitlines()]
            info=json.loads(result.read_text())
            steps=info['memory']['temporal']
            ends=list(simple.checkpoints(c['actions']))
            assert len(log)==len(steps)==len(ends) and info['version']==v
            assert [(t['start'],t['end'],t['stop']) for t in steps]==ends
            assert all(r['views']==z.get('ids',z.get('frames')) for z,r in zip(log,steps))
            assert all(t['views'][-1]==t['end'] and 0<=min(t['views']) and len(t['views'])<=8 for t in steps)
            assert info['memory']['capture']==c['capture']
            assert info['memory']['progress']['instruction']==c['instruction']
            if v==record['method']:
                tail=info['memory'].get('unreviewed')
                last=steps[-1]
                a=c['actions']
                if not last['stop'] and last['end']<len(a):
                    assert tail==dict(start=last['end'],end=len(a),
                        executed=''.join('SFLR'[j] for j in a[last['end']:]))
                else:assert tail is None
            for t,z in zip(steps,log):
                parts=z.get('parts',[z])
                assert len(parts)==t.get('requests',1) and (len(parts)==1 or t['stop'])
                for part in parts:
                    ids=part.get('ids',part.get('frames'))
                    assert 0<=min(ids) and ids==sorted(set(ids)) and len(ids)<=8 and ids[-1]==t['end']
                    physical+=1
            n+=len(steps)
            verified[k]=dict(requests=sha(source),result=sha(result))
        assert len(verified)==300 and n==2018
        fingerprints[v]=verified
        print(v,len(verified),n,physical,flush=True)
    if not SEALED.exists():
        with SEALED.open('x') as f:json.dump(dict(lock=sha(LOCK),time=now(),data=fingerprints),f)
    else:
        saved=json.loads(SEALED.read_text())
        assert saved['lock']==sha(LOCK) and saved['data']==fingerprints

if __name__=='__main__':
    if sys.argv[1]=='lock':lock(sys.argv[2],sys.argv[3:])
    elif sys.argv[1]=='check':print(check()['method'])
    elif sys.argv[1]=='seal':seal()
    else:raise ValueError(sys.argv[1])
