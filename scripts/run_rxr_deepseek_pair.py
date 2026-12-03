"""One direct DeepSeek full-method trial per execution protocol."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts import run_rxr_online100 as online
from core.codex_client import CodexConfig,save,now,sha256
from core.codex_serial_config import DEFAULTS

REL=Path('recovery_ablation/rxr30/run_20261128_01_deepseek_pair')
OUT=ROOT/'outputs'/REL
REC=ROOT/'experiments'/REL
HOME='/mnt/nas/gezuhao/PengTianxiang/codex-deepseek/home'
MODEL='deepseek-flash'
OFF='10879'
ON='4494'
archive=online.ARCH
old=ROOT/'outputs/recovery_ablation/rxr30/run_20261127_01/manifest.json'
def read(p):return json.loads(p.read_bytes())

def work(mode):
    dest=OUT/mode
    start=time.monotonic()
    timing={'started_utc':now()}
    try:
        if mode=='offline':
            from scripts.run_rxr10_checkpoint_review import review_episode
            m=read(old)
            folder=dest/'cases'/OFF/'full/detection'
            folder.mkdir(parents=True)
            conf=CodexConfig(model=MODEL,home=HOME,reasoning_effort='medium',proxy_url=None)
            review_episode(OFF,m,folder,config=conf)
            timing['offline_detection_seconds']=time.monotonic()-start
            if read(folder/'outcome.json')['rollback_target']:
                subprocess.run([online.command(dest)[0],'-Bu',__file__,'recover'],cwd=online.BACKBONE,env=online.environment(0),check=True)
            else:
                save(folder.parent/'score.json',dict(**m['episodes'][OFF]['original'],triggered=False))
        else:
            env=online.environment(0)
            endpoint,env['JEV_API_KEY']=online.credentials()
            save(dest/'config.json',dict(DEFAULTS,model=MODEL,codex_home=HOME,proxy_url=None,reasoning_effort='medium',movement_budget=240,jev_endpoint=endpoint))
            save(dest/'episodes.json',dict(episodes=[dict(episode_id=ON)]))
            # Queue behind the 50-case run on GPU0; keep queueing outside model timing.
            pid=read(online.OUT/'gpu0/model_process.json')['pid']
            while Path('/proc',str(pid)).exists():
                time.sleep(5)
            timing['gpu_queue_seconds']=time.monotonic()-start
            timing['launch_utc']=now()
            with (dest/'native.log').open('x') as log:
                subprocess.run(online.command(dest),cwd=online.BACKBONE,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
            lines=(dest/'native.log').read_text(errors='replace').splitlines()
            def stamp(tag):
                line=next(l for l in lines if tag in l)
                h,m,s=re.findall(r'\[(\d\d):(\d\d):(\d\d\.\d+)\]',line.split(tag)[0])[-1]
                return 3600*int(h)+60*int(m)+float(s)
            timing['episode_seconds']=(stamp('scene_episode TbHJrupSAjP_4494 success:')-stamp('episode start'))%86400
        timing['status']='complete'
    except BaseException:
        timing.update(status='technical_error',detail=traceback.format_exc())
        raise
    finally:
        timing['wall_seconds']=time.monotonic()-start
        timing['finished_utc']=now()
        timing['review_turn_seconds']={str(f.parent.name):read(f)['elapsed_seconds'] for f in dest.rglob('turns/*/response.json')}
        timing['jev_seconds']=sum(r['wall_seconds'] for f in dest.rglob('jev_calls.jsonl') for r in map(json.loads,f.open()))
        timing['recovery_seconds']=sum(max(0,(f.parent/'result.json').stat().st_mtime-f.stat().st_mtime) for f in dest.rglob('endpoint.json') if (f.parent/'result.json').exists())
        for f in dest.rglob('endpoint.json'):
            if (f.parent/'result.json').exists(): 
                anchor=f.parent/'frames/00000.png'
                timing['recovery_seconds']=(f.parent/'result.json').stat().st_mtime-anchor.stat().st_mtime
        save(dest/'timing.json',timing)

if __name__=='__main__':
    for k in list(os.environ):
        if k.lower() in ('https_proxy','http_proxy','all_proxy'):os.environ.pop(k)
    os.environ.update(NO_PROXY='*',no_proxy='*',CODEX_HOME=HOME)
    if sys.argv[1]=='submit':
        OUT.mkdir(parents=True)
        REC.mkdir(parents=True,exist_ok=True)
        jobs={}
        for mode in ('offline','online'):
            dest=OUT/mode;dest.mkdir()
            with (dest/'worker.log').open('x') as log:
                proc=subprocess.Popen([str(archive/'.runtime/crossing_vllm27/bin/python'),'-Bu',__file__,mode],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)
                jobs[mode]=proc.pid
        save(OUT/'launch.json',dict(pids=jobs,model=MODEL,offline=OFF,online=ON,time=now(),commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),source={str(f.relative_to(ROOT)):sha256(f) for f in (Path(__file__),ROOT/'core/codex_client.py',ROOT/'core/codex_serial_review.py',ROOT/'scripts/run_rxr_recovery.py')}))
        print(jobs)
    elif sys.argv[1]=='recover':
        from scripts import run_rxr30_ablation as a
        a.OUT=OUT/'offline';m=read(old);m.update(model=MODEL,effort='medium',reused=[])
        engine={}
        try:a.process_job(m,'full',OFF,0,engine)
        finally:
            if engine:engine['env'].close()
    else:work(sys.argv[1])
