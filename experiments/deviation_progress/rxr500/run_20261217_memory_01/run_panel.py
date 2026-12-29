"""Hash-sample matched routes before loading results. One shared localhost VLM."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT/'outputs/deviation_progress/rxr500'/HERE.name
sys.path[:0] = [str(ROOT), str(HERE.with_name('run_20261217_spatial_01'))]
from core.evo_recovery.structured_replay import evaluate
import sources


def cases(g, start, count):
    fronts = list(sources.fronts(g))
    def route(k):
        return k.split('-')[-1] if g=='open' else k[1:]
    routes = sorted(set(route(k) for k,c in fronts),
                    key=lambda x:hashlib.sha256(('m15-'+g+x).encode()).hexdigest())
    for item in routes[start:start+count]:
        pair = [(k,c) for k,c in fronts if route(k)==item]
        assert len(pair)==2
        for k,c in pair:
            yield (g,k,c)


def panel(name):
    if name=='dev':
        return list(cases('open',0,5))
    if name=='test':
        return list(cases('open',5,15))+list(cases('E',0,10))
    if name=='ablate':
        return list(cases('open',5,5))+list(cases('E',0,5))
    raise ValueError(name)


def main(name, tag):
    jobs=panel(name)
    dest=OUT/tag
    dest.mkdir(exist_ok=False)
    (dest/'manifest.json').write_text(json.dumps([(g,k) for g,k,c in jobs]))
    port=json.loads((OUT/'server.json').read_text())['port']
    def run(job):
        g,k,c=job
        sample=(c['instruction'],c['actions'],ROOT/c['capture'])
        ans=evaluate(sample,sources.expert(k),port,dest/(g+'_'+k),read=name!='ablate')
        return (g,k,len(ans['memory']['temporal']),round(ans['elapsed'],1))
    with ThreadPoolExecutor(8) as pool:
        futures=[pool.submit(run,j) for j in jobs]
        for f in as_completed(futures):
            print(time.strftime('%T'),f.result(),flush=True)

if __name__=='__main__':
    main(*sys.argv[1:])
