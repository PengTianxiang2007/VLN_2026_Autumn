"""Rerun only recordings affected by the rotation-only witness correction."""
from concurrent.futures import ThreadPoolExecutor
import json
import sys
import time
from run_panel import OUT, panel, evaluate, ROOT, sources

def invalid_choice(m):
    actions=''.join(r['executed'] for r in m['temporal'])
    return any(f['choice'] and 'F' not in actions[f['at']:f['via']]
               for r in m['temporal'] for f in r['forks'])

def execute(tag):
    port=json.loads((OUT/'server.json').read_text())['port']
    target=OUT/('checked_'+tag)
    target.mkdir(exist_ok=True)
    jobs=[]
    for g,k,c in panel(tag):
        path=OUT/tag/(g+'_'+k)/'result.json'
        if invalid_choice(json.loads(path.read_text())['memory']):
            jobs.append((g,k,c))
    (target/'manifest.json').write_text(json.dumps([(g,k) for g,k,c in jobs]))
    def run(job):
        g,k,c=job
        folder=target/(g+'_'+k)
        if (folder/'result.json').is_file():return
        sample=(c['instruction'],c['actions'],ROOT/c['capture'])
        result=evaluate(sample,sources.expert(k),port,folder,read=tag!='ablate')
        assert not invalid_choice(result['memory'])
        print(time.strftime('%T'),tag,g,k,len(result['memory']['temporal']),flush=True)
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(run,jobs))

if __name__=='__main__':
    for tag in sys.argv[1:]:
        execute(tag)
