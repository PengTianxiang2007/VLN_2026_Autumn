"""Paired branch-entry handoff in Habitat, sharing the first correction."""
import base64
import json
import math
import os
from pathlib import Path
import pickle
import random
import subprocess
import sys
import time
import traceback
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core.codex_client import now,save,sha256
from core.codex_serial_config import DEFAULTS
from scripts import run_rxr30_ablation as abl
from scripts import run_rxr_online100 as online
from scripts import run_rxr_recovery as robot

REL=Path('recovery_ablation/rxr30/run_20261128_02_branch_handoff')
OUT=ROOT/'outputs'/REL
REC=ROOT/'experiments'/REL
SOURCE=ROOT/'outputs/recovery_ablation/rxr30/run_20261127_01'
MODEL='gpt-6.2-astra'
CAP=240
read=abl.read
service=ROOT/'outputs/recovery_ablation/rxr30/run_20261128_01_deepseek_pair/retained_gpu0/ready.json'
SCHEMA={'type':'object','properties':{k:{'type':'string'} for k in ('completed','remaining_instruction')},'required':['completed','remaining_instruction'],'additionalProperties':False}
PROMPT="""Original route instruction: {original}
Verified progress at the preceding handoff: {progress}
Your current task is to correct the route, returning to retained checkpoint {target} using the observations in your parent review. Inspect the alternatives and physically cross the entrance of the branch consistent with the next uncompleted instruction. Facing it alone is insufficient. Inspect a new observation from inside. Hand back control as soon as entry is verified; do not walk deeper to finish later landmarks. Use observe and forward/turn_left/turn_right. Call finish_return to declare verified branch entry here; this does not STOP the episode. If unable to enter, do not declare. Shared remaining movement budget: {budget}.
At handoff return JSON: completed describes only verified progress. remaining_instruction is a new standalone English R2R instruction from the current viewpoint to the original destination. Preserve the original outstanding landmarks, order and stopping conditions. Remove only demonstrably completed steps. Do not add imagined landmarks. If no handoff, leave both fields empty."""
def post(url,route,data):
    request=urllib.request.Request(url+route,data=json.dumps(data).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request,timeout=240) as r:return json.load(r)

def pose_replay(env,ep,case,shared):
    env.current_episode=ep
    env.reset()
    actions=[r['action_id'] for r in map(json.loads,(Path(case['image']).parent/'trace.jsonl').open())][1:case['alarm_available_frame']+1]
    for act in actions:
        if act:env.step(act)
    env.sim.set_agent_state(case['pose']['xyz'],case['pose']['quaternion_xyzw'])
    for r in map(json.loads,(shared/'calls.jsonl').open()):
        if r['action'] in robot.ACTIONS:env.step(robot.ACTIONS[r['action']])
    check=robot.current_pose(env);wanted=read(shared/'handoff.json')['pose']
    if math.dist(check['xyz'],wanted['xyz'])>.001 or abs(sum(x*y for x,y in zip(check['quaternion_xyzw'],wanted['quaternion_xyzw'])))<.99999:
        raise ValueError('Handoff replay pose mismatch')

def correct(env,ep,folder,case,original,progress,budget,first=False):
    folder.mkdir()
    save(folder/'schema.json',SCHEMA)
    case=dict(case,branch_handoff=True,movement_budget=budget,output_schema=folder/'schema.json',model=MODEL,effort='medium',
              recovery_prompt=PROMPT.format(original=original,progress=progress,target=case['rollback_target'],budget=budget))
    if first:robot.run_case(env,ep,case,folder)
    else:robot.drive_live(env,case,folder,env.sim.get_sensor_observations()['rgb'][:,:,:3])
    result=read(folder/'result.json')
    if result['declared']:
        final=read(folder/'final.txt')
        if not all(final.get(k,'').strip() for k in SCHEMA['required']):raise RuntimeError('Incomplete branch handoff')
        result.update(final)
    result['pose']=robot.current_pose(env)
    save(folder/'handoff.json',result)
    return result

def arm(env,ep,dest,case,shared,original,mode,cfg,url):
    from PIL import Image
    from core.codex_serial_runtime import ReviewWorker
    dest.mkdir()
    hand=read(shared/'handoff.json')
    count=hand['moves'];n=1
    if hand['declared']:pose_replay(env,ep,case,shared)
    started=time.monotonic()
    while hand['declared'] and count<CAP:
        progress=hand['completed']
        command=original if mode=='original' else hand['remaining_instruction']
        post(url,'/agent/StreamVLN/reset',{'reset_index':None})
        seg=dest/f'segment_{n:03d}';seg.mkdir()
        save(seg/'config.json',cfg)
        save(seg/'start.json',dict(episode_id=case['episode_id'],scene=Path(ep.scene_id).stem,
             instruction=original+'\nPreviously verified route progress: '+progress,start_utc=now(),streamvln_instruction=command))
        worker=ReviewWorker(seg,python=online.ARCH/'.runtime/crossing_vllm27/bin/python')
        frame=0;alarm=None
        try:
            while count<CAP:
                rgb=env.sim.get_sensor_observations()['rgb'][:,:,:3]
                f=seg/f'{frame:04d}.png';Image.fromarray(rgb).save(f)
                payload=base64.b64encode(pickle.dumps([dict(rgb=rgb,instruction=command)],protocol=4)).decode()
                act=post(url,'/agent/StreamVLN/step',{'observation':payload})['action'][0][0]
                reply=worker.request(dict(episode_id=case['episode_id'],frame=frame,stop_requested=act==0,native_front=dict(image=f.name,sha256=sha256(f))),lambda:None)
                if reply['decision']=='deviated':
                    alarm=reply;break
                if reply['decision']!=('stop' if act==0 else 'continue'):raise RuntimeError('Unexpected review decision')
                env.step(act)
                with (seg/'actions.jsonl').open('a') as log:log.write(json.dumps(dict(frame=frame,action=act,pose=robot.current_pose(env)))+'\n')
                if not act:break
                count+=1;frame+=1
        finally:worker.close()
        if not alarm:break
        n+=1
        new=dict(case,parent=alarm['thread_id'],rollback_target=alarm['rollback_target'],alarm_available_frame=frame)
        hand=correct(env,ep,dest/f'correction_{n:03d}',new,original,progress,CAP-count)
        count+=hand['moves']
        if hand['declared'] and hand['moves']==0:raise RuntimeError('Branch entry claimed without physical movement')
    metrics=env.get_metrics()
    success=float(metrics['success']) if hand['declared'] and env.episode_over else 0.
    save(dest/'score.json',dict(episode_id=case['episode_id'],success=success,spl=float(metrics['spl']) if success else 0.,
         original=case['original'],corrections=n,movements=count,seconds_after_shared_handoff=time.monotonic()-started,finished=now()))

def run():
    manifest=read(SOURCE/'manifest.json')
    plan=read(OUT/'plan.json')
    url='http://127.0.0.1:'+str(read(service)['port'])
    endpoint,key=online.credentials();os.environ['JEV_API_KEY']=key
    cfg=dict(DEFAULTS,model=MODEL,reasoning_effort='medium',movement_budget=CAP,jev_endpoint=endpoint)
    for eid in plan['ids']:
        dest=OUT/eid;dest.mkdir()
        env=None
        try:
            env,episodes=abl.create_env(manifest,eid,0);ep=episodes[eid]
            data=read(Path(manifest['dataset'])/(eid+'.json'))
            det=abl.reviewdir('full',eid,manifest)
            o=read(det/'outcome.json');frame=o['alarm_available_frame'];f=data['frames'][frame]
            case=dict(episode_id=eid,parent=read(det/'review/codex/session.json')['thread_id'],rollback_target=o['rollback_target'],alarm_available_frame=frame,
                      pose=f['pose'],image=str(Path(manifest['image_root'])/f['path']),original=manifest['episodes'][eid]['original'])
            save(OUT/'live.json',dict(episode_id=eid,phase='shared_correction',utc=now()))
            shared=dest/'first';correct(env,ep,shared,case,data['instruction_en'],'Use the frozen prefix review in this thread.',CAP,True)
            for mode in ('original','rewritten'):
                save(OUT/'live.json',dict(episode_id=eid,phase=mode,utc=now()))
                try:arm(env,ep,dest/mode,case,shared,data['instruction_en'],mode,cfg,url)
                except Exception:save(dest/(mode+'_technical.json'),dict(error=traceback.format_exc(),utc=now()))
        except Exception:save(dest/'technical.json',dict(error=traceback.format_exc(),utc=now()))
        finally:
            if env:env.close()
    save(OUT/'finished.json',dict(utc=now(),scores=len(list(OUT.glob('*/*/score.json')))))

if __name__=='__main__':
    if sys.argv[1]=='run':run()
    else:
        m=read(SOURCE/'manifest.json');pool=[]
        for eid in sorted(m['episodes'],key=int):
            if read(abl.reviewdir('full',eid,m)/'outcome.json')['rollback_target']:pool.append(eid)
        ids=random.Random(2).sample(pool,10);ids.sort(key=lambda e:m['episodes'][e]['scene'])
        OUT.mkdir(parents=True);REC.mkdir(parents=True,exist_ok=True)
        plan=dict(ids=ids,selection_seed=2,source=str(SOURCE),model=MODEL,effort='medium',budget_after_alarm=CAP,
                  created=now(),git=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
                  source_hashes={str(p.relative_to(ROOT)):sha256(p) for p in (Path(__file__),Path(robot.__file__))})
        save(OUT/'plan.json',plan);save(REC/'plan.json',plan)
        with (OUT/'run.log').open('x') as log:
            proc=subprocess.Popen([online.command(OUT)[0],'-Bu',__file__,'run'],cwd=online.BACKBONE,env=online.environment(0),
                                  stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        save(OUT/'launcher.json',dict(pid=proc.pid,time=now()));print(ids,proc.pid)
