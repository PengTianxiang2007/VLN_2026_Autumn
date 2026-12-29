"""Frozen T2 with Terra xhigh. Use existing T2 adapters and separate output ownership."""
import sys,os,subprocess,shutil
from pathlib import Path
from urllib.parse import urlparse
script=Path(__file__).resolve()
here=script.parent
root=here.parents[3]
dest=root/'outputs'/here.relative_to(root/'experiments')
old=dest.parent/'run_20261219_stream_three_full_01'
sys.path.insert(0,str(here.parent/'run_20261219_stream_three_modes_01'))
import full,modes
from core.paths import model_python,model_root,model_environment
from core.evo_recovery.memory import save
full.OUT=dest
full.SERVICE=dest/'service'
cli=root.parents[1]/'bin/codex-peng'
def identity():
    assert modes.base.BINARY==cli and not os.getenv('PENG_RECOVERY_RELAY_KEY')
    assert full.digest(cli)==full.read(old/'launch.json')['isolation']['codex-peng']
def policy():
    identity()
    modes.base.PROMPT=(here/'prompt.txt').read_text().strip()
    modes.SolEpisode.version='M192-Codex-gpt-6.1-terra-xhigh-three-options-preview'
    assert modes.base.TOOLS==full.read(old/'policy.json')['tools']
    assert modes.base.PROMPT==full.read(old/'policy.json')['prompt']
    modes.MODEL=modes.base.MODEL='gpt-6.1-terra'
    modes.EFFORT=modes.base.EFFORT='xhigh'
    assert modes.base.Alarm.run.__globals__['MODEL']==modes.MODEL
    assert modes.base.Alarm.run.__globals__['EFFORT']==modes.EFFORT
    return modes
full.policy=policy
full.read_counter=identity

def freeze():
    assert not (dest/'launch.json').exists()
    v=policy()
    m=full.read(old/'launch.json')
    assert len(set(m['ids']))==len(m['ids'])==100
    m.update(utc=full.now(),variant='t2_terra_xhigh',model=v.MODEL,effort=v.EFFORT,policy=v.SolEpisode.version,workers=[2,5,7],
             reserve_percent=0,pause_at_remaining=None,service_dir=here.name+'/service',
             commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip())
    for p in [script,here/'prompt.txt',root/'core/evo_recovery/service.py']:
        m['source'][str(p.relative_to(root))]=full.digest(p)
    for name,h in m['source'].items():
        assert full.digest(root/name)==h,name
        out=dest/'source'/name
        out.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(root/name,out)
    ev=model_root('streamvln')/'streamvln/streamvln_eval_rxr.py'
    assert full.digest(ev)==m['evaluator_sha256']
    shutil.copyfile(ev,dest/'source'/ev.name)
    for sub in ('locks','episodes'):(dest/sub).mkdir()
    save(dest/'policy.json',dict(prompt=v.base.PROMPT,tools=v.base.TOOLS))
    save(dest/'launch.json',m)
    (dest/'episodes.txt').write_text('\n'.join(m['ids'])+'\n')
    print(m['policy'],len(m['ids']),m['workers'],m['reserve_percent'])

def launch():
    from core.evo_recovery.service import local_server
    manifest=full.read(dest/'launch.json')
    full.SERVICE.mkdir()
    jobs=[]
    try:
        for g in manifest['workers']:
            env=model_environment('streamvln',g)
            env['CUDA_VISIBLE_DEVICES']=subprocess.check_output(['nvidia-smi','-i',str(g),'--query-gpu=uuid','--format=csv,noheader'],text=True).strip()
            with (dest/f'gpu{g}.log').open('xb') as log:
                p=subprocess.Popen([str(model_python('streamvln')),'-Bu',str(script),'--worker',str(g)],env=env,cwd=model_root('streamvln'),stdout=log,stderr=subprocess.STDOUT)
                jobs.append(p)
                print(full.now(),g,p.pid)
        with local_server(1,'route53-qwen27b',full.SERVICE,max_seqs=14,kv_bytes=10*1024**3,eager_read=True) as url:
            (full.SERVICE/'port').write_text(str(urlparse(url).port))
            print(full.now(),'supervisor ready')
            codes=[p.wait() for p in jobs]
        save(dest/'exit.json',dict(utc=full.now(),codes=codes,scored=len(list((dest/'episodes').glob('*/scored.json')))))
        if any(codes):raise SystemExit(1)
    finally:
        for p in jobs:
            if p.poll() is None:p.terminate()
if __name__=='__main__':
    if sys.argv[1]=='--freeze':freeze()
    elif sys.argv[1]=='--launch':launch()
    elif sys.argv[1]=='--worker':full.navigate(int(sys.argv[2]))
