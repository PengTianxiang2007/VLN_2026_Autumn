from pathlib import Path
from types import SimpleNamespace
import sys,os,subprocess,shutil,json,traceback
from urllib.parse import urlparse
here=Path(__file__).resolve().parent
base=here.parents[1]
root=base.parents[3]
home=root.parents[2]
out=root/'outputs/agent_recovery/evo_recovery_v001'/base.name/'one_edit'/here.name
sys.path[:0]=[str(here.parent),str(base),str(root)]
import h15,h13,pairs
from core.evo_recovery.service import reserve,local_server
from core.evo_recovery.runtime import Episode
from core.paths import model_python,model_root,model_environment
ids=(here/'ids.txt').read_text().split()
assert len(ids)==len(set(ids))==50 and not set(ids).intersection((base/'development.txt').read_text().split())
panels={'opennav100':ids,'rxr':(here/'rxr.txt').read_text().split()}
assert len(set(panels['rxr']))==50
def worker(name,port):
    from core.evo_recovery.experts import Experts
    from core.evo_recovery.habitat import World,cohort
    from core.evo_recovery.m192_client import LocalReader
    import habitat,torch
    expert=Experts(name,100)
    for benchmark,subset in panels.items():
        panel(name,port,expert,benchmark,subset)
def panel(name,port,expert,benchmark,subset):
    from core.evo_recovery.habitat import World,cohort
    from core.evo_recovery.m192_client import LocalReader
    import habitat,torch
    a=SimpleNamespace(expert=name,benchmark=benchmark,ids=subset,budget=500,seed=100,max_moves=24,max_interventions=3)
    cfg,ds=cohort(a)
    with LocalReader(str(home/'env/qwen27b-vllm/bin/python'),port) as reader, habitat.Env(config=cfg,dataset=ds) as env:
        for ep in ds.episodes:
            for tag,cls in [('native',Episode),('H9',h13.base.RecoveryEpisode),('H15',h15.RecoveryEpisode)]:
                folder=out/benchmark/(tag+'-'+name)/('episode-'+str(ep.episode_id))
                if (folder/'result.json').is_file():continue
                if folder.exists():folder.rename(folder.with_name(folder.name+'-interrupted-'+str(os.getpid())))
                a.mode='native' if tag=='native' else 'online'
                row=cls(folder,World(env,ep,a.seed),expert,reader,None,a).run()
                print(name,tag,ep.episode_id,row['success'],row['spl'],row['seconds'],flush=True)
                if name=='streamvln':torch.cuda.empty_cache()
def main():
    src=out/'source'
    src.mkdir()
    for f in [here/'run.py',here/'ids.txt',here/'rxr.txt',base/'h9_control.py',base/'pairs.py',*here.parent.glob('*.py')]:shutil.copy(f,src)
    shutil.copytree(root/'core/evo_recovery',src/'evo_recovery',ignore=shutil.ignore_patterns('__pycache__'))
    for f in ['core/rxr_handoff.py','backbone/asenavln/rsi.py','backbone/asenavln/vlnverse/adapter.py','backbone/streamvln/streamvln/streamvln_eval_rxr.py']:shutil.copy(root/f,src)
    print('START',os.getpid(),sum(map(len,panels.values())),'instructions',flush=True)
    with reserve(3,30000),local_server(2,'route53-qwen27b',out,kv_bytes=10*1024**3,max_seqs=14,eager_read=True,startup_timeout=3600) as url:
        for name in ('asenavln','streamvln'):
            with (out/(name+'.log')).open('x') as log:
                for attempt in range(2):
                    cmd=['bash','-ec','source "$1"; shift; exec python -Bu "$@"','run',str(home/('envs/activate-'+name+'.sh')),str(here/'run.py'),'start',name,str(urlparse(url).port)]
                    if subprocess.call(cmd,stdout=log,stderr=subprocess.STDOUT)==0:break
    summary={}
    for benchmark,subset in panels.items():
        for tag in ('H9','H15'):
            rows=[]
            for name in ('asenavln','streamvln'):
                for i in subset:
                    p=out/benchmark/(tag+'-'+name)/('episode-'+i)
                    b=out/benchmark/('native-'+name)/('episode-'+i)
                    if not all((d/'result.json').exists() for d in (b,p)):continue
                    try:
                        r=pairs.paired(p,b)
                        r['repair_queries']+=sum(e.get('job')=='recheck' for e in pairs.events(p))
                        rows.append(r)
                    except Exception:traceback.print_exc()
            if rows:pairs.write(out/benchmark/(tag+'.csv'),rows)
            summary[benchmark+'-'+tag]=pairs.summary(rows) if rows else {}
    (out/'summary.json').write_text(json.dumps(summary,indent=2))
    print('END',summary)
    assert all(s.get('n')==100 for s in summary.values())
if __name__=='__main__':
    if len(sys.argv)==1:main()
    else:
        _,mode,name,port=sys.argv
        if mode=='start':
            env=model_environment(name,3)
            env['CUDA_VISIBLE_DEVICES']=subprocess.check_output(['nvidia-smi','-i','3','--query-gpu=uuid','--format=csv,noheader'],text=True).strip()
            os.chdir(model_root(name))
            os.execve(model_python(name),[str(model_python(name)),'-Bu',str(here/'run.py'),'worker',name,port],env)
        worker(name,int(port))
