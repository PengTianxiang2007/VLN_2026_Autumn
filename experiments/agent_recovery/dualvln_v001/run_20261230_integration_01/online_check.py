"""Pair an existing project's MDW reader with a short-lived DualVLN expert. No billable API."""
import json, os, sys, tempfile, subprocess
from pathlib import Path
from types import SimpleNamespace
from scripts import run_dualvln as app
from scripts.v3b_pool.sessions import reader

def main(dest, reference):
    import torch
    ref=app.read(reference)
    gpu=ref['gpu']
    uid,free=subprocess.check_output(['nvidia-smi','-i',str(gpu),'--query-gpu=uuid,memory.free',
                                '--format=csv,noheader,nounits'],text=True).strip().split(',')
    if uid!=ref['uuid'] or os.environ['CUDA_VISIBLE_DEVICES']!=uid or int(free)<27000:
        raise RuntimeError('Reserved navigation GPU changed or has insufficient headroom')
    if not Path('/proc',str(ref['pid'])).exists():
        raise RuntimeError('Missing live reader')
    torch.cuda.set_per_process_memory_fraction(0.43)
    mdw=app.broker.connect(Path(ref['service_dir']),reference.parent.name)
    agent=app.DualVLN(100,'flash_attention_2')
    with tempfile.TemporaryDirectory(prefix='dual-check-',dir='/tmp') as tmp:
        d=Path(tmp);(d/'key').write_bytes(os.urandom(32))
        results=[]
        for mode in ['native','repeat']:
            out=dest/mode
            tag=f'{gpu}-{ref["qwen_gpu"]}-dual-{mode}'
            work=out/'workers'/tag
            work.mkdir(parents=True)
            (out/'episodes').mkdir()
            p,files=app.protocol(SimpleNamespace(benchmark='opennav100',ids=['824'],mode=mode,
                            attention='flash_attention_2',lanes=1))
            p.update(max_interventions=0,check='parity_no_api')
            app.freeze(out,files+[Path(__file__).resolve()],p)
            pool=app.Pool(out,None,1)
            lane=pool.join(tag,'dualvln_opennav100')[0]
            remote=app.Resident(agent,reader(mdw) if mode=='repeat' else None)
            with app.broker.publish(d,tag,remote),app.broker.publish(d,'broker-'+mode,pool):
                args=SimpleNamespace(worker=tag,lane=lane,group='dualvln_opennav100',
                    qwen_gpu=ref['qwen_gpu'],output=out)
                (work/lane).mkdir()
                app.drive(args,p,app.broker.connect(d,'broker-'+mode),d)
            rec=app.read(out/'episodes/824/scored.json')['result']
            print(mode,rec['steps'],rec['success'],rec['job_costs'],flush=True)
            app.report(out,p,'check_only')
            log=next((out/'episodes/824').glob('attempt-*/events.jsonl'))
            rows=[json.loads(line) for line in log.read_text().splitlines()]
            actions=[r.get('executed') for r in rows if r['kind']=='observation']
            results.append((rec,actions))
    (a,act),(b,watched)=results
    assert a['model_calls']==0 and b['model_calls']>0 and act==watched and a['spl']==b['spl']
    record=dict(test='no_external_api',episode=a['episode_id'],seed=a['seed'],steps=a['steps'],
                parity=True,interventions=b['takeovers'],qwen_calls=b['model_calls'],jobs=b['job_costs'],
                attention=agent.attention,peak_mib=torch.cuda.max_memory_allocated()//2**20)
    app.save(dest/'parity.json',record)
    print(record,flush=True)

if __name__=='__main__':
    main(*[Path(p).resolve() for p in sys.argv[1:]])
