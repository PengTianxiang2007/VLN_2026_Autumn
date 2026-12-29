"""Finish the predeclared manifest after interruption. Never mix partial timelines."""
from run_panel import OUT, ROOT, main, panel, evaluate, sources
import json, time
import shutil, os
from concurrent.futures import ThreadPoolExecutor, as_completed

def finish(name,tag):
    jobs=panel(name)
    dest=OUT/tag
    if not dest.exists():
        return main(name,tag)
    assert json.loads((dest/'manifest.json').read_text())==[[g,k] for g,k,c in jobs]
    port=json.loads((OUT/'server.json').read_text())['port']
    def run(job):
        g,k,c=job
        folder=dest/(g+'_'+k)
        if (folder/'result.json').exists(): return
        if folder.exists():
            move=OUT/(tag+'_interrupted_'+str(os.getpid()))
            move.mkdir(exist_ok=True)
            shutil.move(str(folder), str(move/folder.name))
        sample=(c['instruction'],c['actions'],ROOT/c['capture'])
        a=evaluate(sample,sources.expert(k),port,folder,read=name!='ablate')
        print(time.strftime('%T'),g,k,len(a['memory']['temporal']),round(a['elapsed'],1),flush=True)
    with ThreadPoolExecutor(8) as pool:
        futures=[pool.submit(run,j) for j in jobs]
        for f in as_completed(futures):f.result()

if __name__=='__main__':
    for group in ('test','ablate'):
        finish(group,group)
        print('finished',group,flush=True)
