"""Bind only observation inputs to the pre-existing checksums. No scores in the queue."""
from pathlib import Path
from hashlib import sha256
import json, sys, time, subprocess, shutil
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
OLD=HERE.with_name('run_20261217_memory_04')
sys.path.insert(0,str(ROOT))
from core.evo_recovery import simple
def load(p):return json.loads(p.read_bytes())
def digest(p):return sha256(p.read_bytes()).hexdigest()
def fixed10(actions):
    start=0
    for end in range(len(actions)+1):
        if end<len(actions) and actions[end]==0:
            yield start,end,True
            return
        if end-start==10:
            yield start,end,False
            start=end
def write_once(p,x):
    if p.exists():
        assert load(p)==x, p
    else:
        with p.open('x') as f:json.dump(x,f,ensure_ascii=False,indent=1)
def prepare():
    lock=OLD/'locked.json'
    assert digest(lock)==load(HERE.parents[1]/'current_best.json')['lock_sha256']
    cfg=load(lock)
    assert cfg['method']=='M192' and cfg['navigation_seed']==100 and cfg['qwen_seed']==2
    files={}
    for name in ('simple','structured','route_review','route_review_interval','route_review_stop'):
        path=f'core/evo_recovery/{name}.py'
        files[path]=digest(ROOT/path)
        assert files[path]==cfg['sources'][path],path
    data={}
    for g in ['A','B','long','rest','C']:
        run='run_20261216_evo_locked_01' if g=='C' else 'run_20261216_evo_waves_01'
        for case in load(ROOT/'outputs/deviation_progress/opennav100'/run/(g+'.json')):
            data['open',case['key']]=case
    assert len(data)==200
    rgb=OUT.with_name('run_20261217_spatial_02')/'rgb'
    tasks=[]
    for panel in ['confirm','heldF']:
        inputs=OLD/(panel+'_tasks.json')
        files[str(inputs.relative_to(ROOT))]=digest(inputs)
        group=[]
        for g,k,n,h in load(inputs):
            c=data[g,k] if g=='open' else load(rgb/(k+'.json'))
            text,a,cap=c['instruction'],c['actions'],c['capture']
            assert sha256(json.dumps([text,a,cap]).encode()).hexdigest()==h,(g,k)
            assert len(list(simple.checkpoints(a)))==n and set(a)<={0,1,2,3} and 0 not in a[:-1]
            assert (ROOT/cap/'0000.png').is_file(),cap
            group.append(dict(group=g,key=k,expert='asena' if k.startswith(('asena-','A')) else 'streamvln',
                              instruction=text,actions=a,capture=cap,adaptive=n,fixed10=len(list(fixed10(a))),sha=h))
        assert all(x['instruction']==y['instruction'] and x['expert']!=y['expert'] for x,y in zip(group[::2],group[1::2]))
        print(panel,len(group),{k:sum(c[k] for c in group) for k in ('adaptive','fixed10')},flush=True)
        tasks.extend(group)
    assert len({(c['group'],c['key']) for c in tasks})==len(tasks)==500
    write_once(OUT/'inputs.json',tasks)
    write_once(HERE/'inputs.sha.json',dict(git=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
                                          lock=digest(lock),files=files,inputs=digest(OUT/'inputs.json')))
if __name__=='__main__':prepare()
