"""Frozen, label-free replay. Only identical archived questions may be reused."""
import sys,json,os,time,traceback
from concurrent.futures import ThreadPoolExecutor,as_completed
from cohort_night import ROOT,HERE,OUT,panel,summary,sources,simple,structured
from core.evo_recovery import structured_replay,arrival,simple_replay
from probe import WHOLE
from trail import TRACK
import first

def get_cached(g,k,c,log):
    events={(x['job'],x['end']):x for x in sources.events(
        sources.DATA[g]/'binary'/(k+'.jsonl')) if 'error' not in x}
    def ask(instruction,ids,prompt,context):
        assert WHOLE==simple.WHOLE and TRACK==simple.TRACK and instruction==c['instruction']
        key={WHOLE:'global',TRACK:'track'}[prompt],ids[-1]
        x=events[key]
        assert x['ids']==ids and x['context']==context
        margin=round(x['lp'].get('No',x['floor'])-x['lp'].get('Yes',x['floor']),5)
        print(json.dumps(dict(cached=key[0],ids=ids,context=context,margin=margin,
                              usage=x['usage'],seconds=x['seconds'])),file=log,flush=True)
        return margin
    return ask

def detect(version,port,g,k,c,log,memory):
    folder=ROOT/c['capture']
    actions=c['actions']
    stop=get_cached(g,k,c,log)
    ordinary=structured_replay.qwen(port,folder,log)
    if version=='M16':
        return arrival.monitor(memory,actions,ordinary,stop,version)
    if version=='M20':
        check=first.session(port,folder,log)
        def ask(ids,data):
            return (ordinary if data['proposed_stop'] else check)(ids,data)
        return first.monitor(memory,actions,ask,stop)
    raise ValueError(version)

def main(tag):
    version,phase=tag.split('_',1)
    start=time.monotonic()
    port=json.loads((OUT/'server.json').read_text())['port']
    dest=OUT/tag
    dest.mkdir(exist_ok=True)
    tasks=panel(phase)
    manifest=summary(tasks)
    assert [list(r) for r in manifest]==json.loads((HERE/(phase+'_tasks.json')).read_text())
    def evaluate(job):
        g,k,c=job
        path=dest/(g+'_'+k)
        done=path/'result.json'
        if done.is_file():return
        if path.exists():path.rename(dest/(path.name+'.partial-'+str(time.time_ns())))
        path.mkdir()
        t=time.monotonic()
        m=structured.new_memory(c['instruction'])
        m['capture']=c['capture']
        with (path/'requests.jsonl').open('x') as log:
            rows=list(detect(version,port,g,k,c,log,m))
        n=len(rows)
        assert n==len(list(simple.checkpoints(c['actions'])))==len((path/'requests.jsonl').read_text().splitlines())
        result=dict(memory=m,seconds=time.monotonic()-t,version=version,expert=sources.expert(k))
        tmp=path/'pending'
        tmp.write_text(json.dumps(result,ensure_ascii=False))
        tmp.replace(done)
        print(time.strftime('%T'),tag,g,k,n,round(result['seconds'],1),flush=True)
    tasks.sort(key=lambda x:len(list(simple.checkpoints(x[2]['actions']))),reverse=True)
    errors=0
    print('begin',tag,len(tasks),time.strftime('%T'),flush=True)
    with ThreadPoolExecutor(int(os.environ.get('N_CONCURRENT','14'))) as pool:
        futures={pool.submit(evaluate,x):x[:2] for x in tasks}
        for f in as_completed(futures):
            try:f.result()
            except Exception:
                print('failed',futures[f],flush=True)
                traceback.print_exc()
                errors+=1
    print('finished',tag,round(time.monotonic()-start,2),'errors',errors,flush=True)
    if errors:raise RuntimeError(f'{errors} tasks need attention')
if __name__=='__main__':main(sys.argv[1])
