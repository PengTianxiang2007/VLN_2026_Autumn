"""Blind M15 collection plus terminal-only comparisons from the same action prefixes."""
import json
import sys
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs/deviation_progress/rxr500'/HERE.name
PREV=OUT.with_name('run_20261217_memory_01')
sys.path[:0]=[str(ROOT),str(HERE.with_name(PREV.name)),str(HERE.with_name('run_20261217_simple_01'))]
from run_panel import cases, sources
from core.evo_recovery import structured_replay, structured, simple

def panel(dev):
    return (list(cases('open',0,20))+list(cases('E',0,10)) if dev else
            list(cases('open',20,30))+list(cases('E',10,30)))

def folder(dev,g,k):
    if dev:
        for part in ('checked_test','test','dev02'):
            p=PREV/part/(g+'_'+k)
            if (p/'result.json').is_file():return p
        raise FileNotFoundError(k)
    return OUT/'base'/(g+'_'+k)

def records(dev,g,k):
    return [json.loads(l) for l in (folder(dev,g,k)/'requests.jsonl').read_text().splitlines()]

def replay_prefix(dev,g,k,c):
    memory=structured.new_memory(c['instruction'])
    rows=records(dev,g,k)
    timeline=list(simple.checkpoints(c['actions']))
    assert len(rows)==len(timeline)
    for (start,end,stop),r in zip(timeline,rows):
        frames,data=structured.review_input(memory,c['actions'],start,end,stop)
        assert data==r['data'] and frames==r['frames'], (g,k,end)
        if stop:break
        structured.update(memory,frames,data,r['answer'],c['actions'][:end])
    return memory

def main(kind):
    dev=kind.endswith('_dev')
    dest=OUT/kind
    dest.mkdir(exist_ok=True)
    tasks=panel(dev)
    assert len(tasks)==(60 if dev else 120)
    manifest=[(g,k,len(list(simple.checkpoints(c['actions'])))) for g,k,c in tasks]
    target=dest/'manifest.json'
    if target.exists():assert json.loads(target.read_text())==[list(x) for x in manifest]
    else:target.write_text(json.dumps(manifest))
    port=json.loads((OUT/'server.json').read_text())['port']
    def run(task):
        g,k,c=task
        path=dest/(g+'_'+k)
        done=path/'result.json'
        if done.is_file():return
        if path.exists():
            path.rename(dest/(path.name+'.partial-'+str(time.time_ns())))
        if kind=='base':
            sample=(c['instruction'],c['actions'],ROOT/c['capture'])
            structured_replay.evaluate(sample,sources.expert(k),port,path)
        else:
            from core.evo_recovery import arrival
            memory=replay_prefix(dev,g,k,c)
            path.mkdir()
            if c['actions'][-1]==0:
                start,end,stop=list(simple.checkpoints(c['actions']))[-1]
                with (path/'requests.jsonl').open('x') as log:
                    ask=arrival.make_judge(kind.split('_')[0],port,ROOT/c['capture'],log)
                    arrival.terminal(memory,c['actions'],start,end,ask,kind.split('_')[0])
            done.write_text(json.dumps(dict(memory=memory)))
        print(time.strftime('%T'),kind,g,k,flush=True)
    # Run longer records first within the fixed cohort to reduce idle time at the end.
    tasks.sort(key=lambda row:len(row[2]['actions']),reverse=True)
    with ThreadPoolExecutor(14) as pool:
        jobs=[pool.submit(run,task) for task in tasks]
        failures=0
        for f in as_completed(jobs):
            try:f.result()
            except Exception as err:
                failures+=1
                print(type(err).__name__,str(err)[:180],flush=True)
    if failures:raise RuntimeError(f'{failures} cases need a retry')
    print('complete',kind,flush=True)
if __name__=='__main__':main(sys.argv[1])
