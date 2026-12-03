"""Finish the supervised pair, then replay its first handoffs without review."""
import base64
import os
from pathlib import Path
import pickle
import subprocess
import sys
import time
import traceback
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts import run_rxr_handoff_parallel as upstream
h=upstream.h
REL=Path('recovery_ablation/rxr30/run_20261128_03_single_handoff')
OUT=h.ROOT/'outputs'/REL
REPAIR=h.OUT/'parallel'/'resume_01'

def lane(gpu):
    mode=('original','rewritten')[gpu]
    url='http://127.0.0.1:'+str(h.read(REPAIR/'service/ready.json' if gpu and not os.environ.get('RXR_SHARE_GPU0') else h.service)['port'])
    m=h.read(h.SOURCE/'manifest.json')
    for eid in h.read(OUT/'plan.json')['ids']:
        d=OUT/eid/mode
        d.mkdir(parents=True)
        env=None
        try:
            shared=h.OUT/eid/'first'
            hand=h.read(shared/'handoff.json')
            original=m['episodes'][eid]['original']
            count=hand['moves']
            score=dict(episode_id=eid,original=original,success=0.,spl=0.,first_correction_moves=count)
            if hand['declared']:
                data=h.read(Path(m['dataset'])/(eid+'.json'))
                alarm=h.read(h.abl.reviewdir('full',eid,m)/'outcome.json')['alarm_available_frame']
                f=data['frames'][alarm]
                env,eps=h.abl.create_env(m,eid,0)
                h.pose_replay(env,eps[eid],dict(image=str(Path(m['image_root'])/f['path']),pose=f['pose'],alarm_available_frame=alarm),shared)
                instruction=data['instruction_en'] if gpu==0 else hand['remaining_instruction']
                h.save(d/'start.json',dict(time=h.now(),instruction=instruction,pose=hand['pose'],source=str(shared)))
                started=time.monotonic()
                h.post(url,'/agent/StreamVLN/reset',{'reset_index':None})
                stop=False
                with (d/'actions.jsonl').open('x') as log:
                    while count<h.CAP:
                        rgb=env.sim.get_sensor_observations()['rgb'][:,:,:3]
                        payload=base64.b64encode(pickle.dumps([dict(rgb=rgb,instruction=instruction)],protocol=4)).decode()
                        action=h.post(url,'/agent/StreamVLN/step',dict(observation=payload))['action'][0][0]
                        env.step(action)
                        log.write(h.json.dumps(dict(action=action,pose=h.robot.current_pose(env),elapsed=time.monotonic()-started))+'\n')
                        if action==0:
                            stop=True
                            break
                        count+=1
                metrics=env.get_metrics()
                score.update(success=float(metrics['success']) if stop else 0.,spl=float(metrics['spl']) if stop else 0.,
                             stop_reason='stop' if stop else 'budget',seconds_after_shared_handoff=time.monotonic()-started)
            else:score.update(stop_reason='no_verified_entry',seconds_after_shared_handoff=0.)
            h.save(d/'score.json',dict(score,movements=count,finished=h.now()))
        except Exception:h.save(d/'technical.json',dict(error=traceback.format_exc(),utc=h.now()))
        finally:
            if env:env.close()

def spawn(args,env,cwd,log):
    with log.open('xb') as stream:
        return subprocess.Popen(args,env=env,cwd=cwd,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)

def schedule():
    py=h.online.command(OUT)[0]
    svc=spawn([py,'-Bu',str(h.online.ARCH/'benchmarks/vlnverse/runner/service.py'),'--method','StreamVLN','--checkpoint',str(h.online.CHECKPOINT),'--output',str(REPAIR/'service'),'--smoke-steps','0'],h.online.environment(1),h.online.ARCH,REPAIR/'service.log')
    try:
        while not (REPAIR/'service/ready.json').exists():
            if svc.poll() is not None:raise RuntimeError('GPU1 service failed')
            time.sleep(1)
        for stage in ('supervised','single'):
            pair=[spawn([py,'-Bu',__file__,stage,str(g)],h.online.environment(g),h.online.BACKBONE,OUT/f'{stage}_{g}.log') for g in (0,1)]
            h.save(OUT/'status.json',dict(stage=stage,pids=[p.pid for p in pair],utc=h.now()))
            codes=[p.wait() for p in pair]
            if any(codes):raise RuntimeError(str(codes))
            if stage=='supervised':
                h.save(h.OUT/'finished.json',dict(utc=h.now(),scores=len(list(h.OUT.glob('[0-9]*/*/score.json')))))
        h.save(OUT/'status.json',dict(stage='finished',scores=len(list(OUT.glob('[0-9]*/*/score.json'))),utc=h.now()))
    finally:
        if svc.poll() is None:svc.terminate();svc.wait()

if __name__=='__main__':
    cmd=sys.argv[1]
    if cmd=='submit':
        OUT.mkdir(parents=True)
        REPAIR.mkdir()
        for e in h.read(h.OUT/'plan.json')['ids']:
            f=h.OUT/e/'technical.json'
            if f.exists():
                assert 'val_unseen_guide.json.gz' in h.read(f)['error']
                f.rename(REPAIR/(e+'_previous_error.json'))
        (h.OUT/'finished.json').rename(REPAIR/'previous_finished.json')
        ids=h.read(h.OUT/'plan.json')['ids']
        plan=dict(ids=ids,source=str(h.OUT),arms=['original','rewritten'],budget=h.CAP,seed=100,created=h.now(),
                  git=subprocess.check_output(['git','rev-parse','HEAD'],cwd=h.ROOT,text=True).strip(),source_sha256=h.sha256(Path(__file__)))
        h.save(OUT/'plan.json',plan)
        rec=h.ROOT/'experiments'/REL;rec.mkdir(parents=True,exist_ok=True);h.save(rec/'plan.json',plan)
        p=spawn([sys.executable,'-Bu',__file__,'schedule'],os.environ.copy(),h.ROOT,OUT/'scheduler.log')
        h.save(OUT/'queue.json',dict(pid=p.pid,utc=h.now(),phase='after_supervised_pair'));print(p.pid)
    elif cmd=='schedule':schedule()
    elif cmd=='supervised':
        upstream.PAR=REPAIR
        upstream.worker(int(sys.argv[2]))
    else:lane(int(sys.argv[2]))
