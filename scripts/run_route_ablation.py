"""Freeze and run 45 paired offline recovery cases, grouped by scene/case/arm."""
import argparse
import copy
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core.codex_client import now,save,sha256,process_start_ticks
from core.route_ablation_review import DATA,observations,node,session,review_config,run_uniform,run_terminal,uniform_frames

RUN_NAME=os.environ.get('VLN_ROUTE_ABLATION_RUN','run_20261127_01')
if not RUN_NAME.replace('_','').isalnum():raise ValueError('Invalid run identifier')
EXPERIMENT=ROOT/'experiments/recovery_ablation/v001'/RUN_NAME
RUN_OUT=ROOT/'outputs/recovery_ablation/v001'/RUN_NAME
GPU=int(os.environ.get('VLN_ROUTE_ABLATION_GPU','0'))
if GPU not in (0,1):raise ValueError('Invalid GPU')
OUT=RUN_OUT/f'gpu{GPU}' if 'VLN_ROUTE_ABLATION_GPU' in os.environ else RUN_OUT
CAPTURE=ROOT/'outputs/multiview_capture/v001/run_20261117_03'
EXCLUDED={47,16,37,25,41,8,40,50}
ARMS=('full','uniform','terminal')
PYTHON=ROOT/'.runtime/crossing_vllm27/bin/python'


def read(p):return json.loads(Path(p).read_text())


DUAL_SCENES=(
    ('0036','0232','0234','0128_fix','0113','0294','0258','0285'),
    ('0226','0147','0165','0257','0123_fix','0243','0259','0290'),
)


def prepare_dual():
    previous=RUN_OUT.parent/'run_20261127_03'
    previous_manifest=read(previous/'manifest.json')
    scored={p.parent.parent.name for p in previous.glob('C*/full/score.json') if read(p)['phase']=='scored'}
    expected={'C02','C03','C11','C17','C19','C20','C21','C22','C23','C30','C43'}
    if scored!=expected:raise RuntimeError('Full-method scores changed since the 34-case selection')
    pending=[c for c in previous_manifest['cases'] if c['case'] not in scored]
    groups=[]
    for gpu,scenes in enumerate(DUAL_SCENES):
        group=[dict(c,gpu=gpu,model='gpt-6.2-astra',budget=240)
               for scene in scenes for c in pending if c['scene']=='kujiale_'+scene]
        for c in group:
            if c['full_review']:
                origin=Path(c['full_review'])/'codex/session.json'
                c['source_review_model']=read(origin)['config']['model']
        groups.append(group)
    cases=groups[0]+groups[1]
    if (list(map(len,groups))!=[17,17] or len({c['episode'] for c in cases})!=34 or
        {c['case'] for c in cases}!={c['case'] for c in pending}):
        raise RuntimeError('Scene split does not cover the confirmed cases exactly once')
    manifest=dict(created_at=now(),seed=2,arms=ARMS,model='gpt-6.2-astra',reasoning_effort='medium',
                  proxy='http://127.0.0.1:7892',movement_budget=240,excluded_scored=sorted(scored),
                  source_manifest_sha256=sha256(previous/'manifest.json'),cases=cases)
    EXPERIMENT.mkdir(parents=True,exist_ok=True)
    RUN_OUT.mkdir(parents=True,exist_ok=False)
    save(EXPERIMENT/'manifest.json',manifest)
    save(RUN_OUT/'manifest.json',manifest)
    for gpu,group in enumerate(groups):
        lane=RUN_OUT/f'gpu{gpu}'
        (lane/'jobs').mkdir(parents=True)
        for c in group:
            for arm in ARMS:(lane/c['case']/arm).mkdir(parents=True)
        save(lane/'manifest.json',dict(manifest,gpu=gpu,cases=group))
        write_summary(group,lane)
    snapshot()
    write_summary(cases,RUN_OUT,dual=True)
    print('Prepared 34 cases, 102 arms, 17 cases on each GPU',flush=True)


def prepare():
    EXPERIMENT.mkdir(parents=True,exist_ok=True)
    OUT.mkdir(parents=True,exist_ok=False)
    (OUT/'jobs').mkdir()
    original_inputs=[ROOT/'experiments/crossing_checkpoint/codex_dedup_v006_1'/n/'input.json'
        for n in ('run_20261124_04_astra_standard_all53','run_20261124_01_astra_c01_c11')]
    cases={c['case_number']:c for p in original_inputs for c in read(p)['cases']}
    assert len(cases)==53
    sources={}
    for run in ('run_20261125_01_terminal4','run_20261125_02_random5','run_20261125_09_gap6_remaining34'):
        for p in (ROOT/'outputs/codex_tasks/deviation_progress/codex_memory_v002'/run/'cases').glob('*/result.json'):
            r=read(p);sources[r['case_number']]=p
    history={}
    config=None
    for run in ('run_20261126_08_five_goal120','run_20261126_09_four_goal180'):
        old=ROOT/'experiments/inverse_rollback/codex_tools_v001'/run
        specs={c['case']:c for c in read(old/'cases.json')}
        for score in read(ROOT/'outputs/inverse_rollback/codex_tools_v001'/run/'scores.json')['cases']:
            cid=score['case'];history[cid]=dict(score=score,source=str(old.relative_to(ROOT)),spec=specs[cid])
            config=specs[cid]['config']
    manifest=[]
    for n in sorted(set(cases)-EXCLUDED):
        c=cases[n];eid=c['episode_id'];cid=f'C{n:02}'
        task=read(DATA/'inputs'/eid/'task.json');fronts=observations(eid);end=len(fronts)-1
        attempts=[p for p in (CAPTURE/'capture/episodes'/eid).glob('attempt_*') if (p/'complete.json').exists()]
        matched=[p for p in attempts if read(p/'complete.json')['metrics']['reproduction_run_seed']==2]
        if len(matched)!=1:raise RuntimeError('Ambiguous recorded attempt: '+eid)
        capture=matched[0]
        baseline=read(capture/'complete.json')['metrics']
        assert baseline['episode_id']==eid and int(baseline['reproduction_episode_seed'])==task['episode_seed']
        spec=copy.deepcopy(c)
        if n not in sources:
            from core.codex_node_dedup import prepare_candidates
            scores=ROOT/'outputs/crossing_checkpoint/online_sampling_v001/run_20261118_01/episodes'/eid/'scores.json'
            stream=json.loads(subprocess.check_output(['node',str(ROOT/'scripts/replay_jev_online_sampling.cjs'),
                '--version','v002','--mode','active','--input',str(scores)],cwd=ROOT))
            frames=[dict(image=r['native_front']['sha256'],path=r['native_front']['image']) for r in fronts]
            spec['nodes']=prepare_candidates(dict(case_number=n,frames=frames),stream['nodes'])
            for point in spec['nodes']:
                point['images']=[im for im in point['images'] if im['label'] in ('F-2','F0','F+2')]
            spec.update(terminal_node=node(n,'END',end,fronts,terminal=True),instruction_en=task['instruction'],
                        deviation_review='codex_memory_v002',max_frame_gap=6,sampler_version='v002',sampler_mode='active')
        row=dict(number=n,case=cid,episode=eid,scene=task['scene'],seed=2,instruction=task['instruction'],
                 budget=120 if cid in ('C11','C17','C43','C23','C20') else 180,terminal_frame=end,
                 capture=str(capture.relative_to(ROOT)),config=config,full_input=spec,
                 full_review=str(sources[n].parent) if n in sources else None,
                 baseline=dict(success=bool(baseline['success']),spl=baseline['spl'],NE=baseline['NE']),
                 old_recovery=history.get(cid))
        if n in sources:
            kept=[v for v in read(sources[n])['effective_nodes'] if not v.get('terminal_node') and v['id']!='END']
            row['retained_count']=len(kept)
            row['uniform_frames']=uniform_frames(len(kept),end)
        manifest.append(row)
    # Within a scene begin with a pending, already-triggered full recovery so
    # actual restoration/tool execution can be confirmed without extra trials.
    def priority(c):
        triggered=bool(c['full_review'] and read(Path(c['full_review'])/'result.json').get('rollback_target'))
        return (c['scene'],not(triggered and not c['old_recovery']),c['number'])
    manifest.sort(key=priority)
    assert len(manifest)==45 and {c['number'] for c in manifest}==set(range(1,54))-EXCLUDED
    save(EXPERIMENT/'manifest.json',dict(created_at=now(),seed=2,excluded=sorted(EXCLUDED),
         arms=ARMS,order='scene, case, arm',model='gpt-6-astra',reasoning_effort='medium',
         proxy='http://127.0.0.1:7892',cases=manifest))
    shutil.copy2(EXPERIMENT/'manifest.json',OUT/'manifest.json')
    for c in manifest:
        for arm in ARMS:(OUT/c['case']/arm).mkdir(parents=True)
        if c['old_recovery']:
            old=c['old_recovery'];r=copy.deepcopy(old['score'])
            r.update(reused=True,source=old['source'],historical_start_frame=old['spec']['start_frame'],
                     historical_protocol=True)
            save(OUT/c['case']/'full/score.json',r)
    snapshot()
    summarize(manifest)
    print(json.dumps(dict(prepared=45,scenes=len({c['scene'] for c in manifest}),reused=9,output=str(OUT))),flush=True)


def snapshot():
    paths=[Path(__file__),ROOT/'core/route_ablation_review.py',ROOT/'core/route_ablation_sim.py',
           ROOT/'core/codex_client.py',ROOT/'core/codex_serial_guard.py',ROOT/'core/codex_checkpoint_review.py',
           ROOT/'core/codex_deviation_review.py',ROOT/'scripts/vlnverse_robot_bridge.py',
           ROOT/'scripts/vlnverse_robot_mcp.py',ROOT/'scripts/codex_vlnverse_robot.sh',
           ROOT/'experiments/inverse_rollback/pose_hold/run_20261126_03_f57/switch_scene.py',
           ROOT/'experiments/inverse_rollback/codex_tools_v001/run_20261126_09_four_goal180/prompt.txt',
           *EXPERIMENT.glob('*.md'),EXPERIMENT/'manifest.json']
    for p in paths:
        target=OUT/'source'/p.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,target)
    save(OUT/'source_manifest.json',dict(git_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
         sha256={str(p.relative_to(ROOT)):sha256(p) for p in paths}))
    (OUT/'source.diff').write_bytes(subprocess.check_output(['git','diff'],cwd=ROOT))


def summarize(cases):
    write_summary(cases,OUT)
    if OUT!=RUN_OUT:
        with (RUN_OUT/'.summary.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            write_summary(read(RUN_OUT/'manifest.json')['cases'],RUN_OUT,dual=True)


def write_summary(cases,directory,dual=False):
    result={}
    for arm in ARMS:
        entries=[]
        for c in cases:
            base=directory/f'gpu{c["gpu"]}' if dual else directory
            p=base/c['case']/arm/'score.json'
            if p.exists():entries.append(read(p))
        rows=[r for r in entries if r['phase']=='scored']
        n=len(rows)
        current=dict(successes=sum(r['success'] for r in rows),scored=n,
            sr=sum(r['success'] for r in rows)/n if n else None,
            mean_spl=sum(r['spl'] for r in rows)/n if n and all(r['spl'] is not None for r in rows) else None,
            mean_spl_range=[sum(r['spl_range'][i] for r in rows)/n for i in (0,1)] if n else None)
        baseline=dict(successes=sum(r['baseline']['success'] for r in rows),scored=n,
            sr=sum(r['baseline']['success'] for r in rows)/n if n else None,
            mean_spl=sum(r['baseline']['spl'] for r in rows)/n if n else None)
        result[arm]=dict(current=current,baseline=baseline,remaining=len(cases)-n,
                         historical_reused=sum(bool(r.get('reused')) for r in rows))
    save(directory/'summary.json',dict(updated_at=now(),arms=result))


def no_recovery(case, arm):
    b=case['baseline']
    save(OUT/case['case']/arm/'score.json',dict(case=case['case'],episode_id=case['episode'],seed=2,
         phase='scored',success=b['success'],spl=b['spl'],spl_range=[b['spl'],b['spl']],baseline=b,
         reason='no_deviation_use_recorded_original',reused=False,recovery=None))


def worker():
    cases=read(OUT/'manifest.json')['cases']
    launch=read(OUT/'launch.json');pid=launch['simulator_pid']
    def check():
        if (OUT/'halt.json').exists():raise RuntimeError('Simulator halted; see halt.json')
        if process_start_ticks(pid)!=launch['simulator_start_ticks']:raise RuntimeError('Simulator identity changed')
    try:
        for c in cases:
            full_dir=Path(c['full_review']) if c['full_review'] else OUT/c['case']/'full/review'
            if not (full_dir/'result.json').exists():
                save(OUT/'status.json',dict(phase='reviewing',case=c['case'],scene=c['scene'],arm='full',updated_at=now()))
                from core.codex_checkpoint_review import run_case
                run_case(c['full_input'],DATA,full_dir,review_config(c),session_factory=session)
            full=read(full_dir/'result.json')
            for arm in ARMS:
                check();directory=OUT/c['case']/arm
                if (directory/'score.json').exists():continue
                save(OUT/'status.json',dict(phase='reviewing',case=c['case'],scene=c['scene'],arm=arm,updated_at=now()))
                if arm=='full':result=full;review_dir=full_dir
                else:
                    review_dir=directory/'review'
                    result=(run_uniform(c,full,review_dir) if arm=='uniform' else run_terminal(c,review_dir))
                save(directory/'review_source.json',dict(directory=str(review_dir),sha256=sha256(review_dir/'result.json')))
                if not result.get('rollback_target'):
                    no_recovery(c,arm);summarize(cases);continue
                last=result['deviation_reviews'][-1]
                if last.get('terminal_node'):frame=c['terminal_frame']
                else:
                    current=next(n for n in result['effective_nodes'] if n['candidate_id']==last['current_id'])
                    frame=current['ready_at_frame']
                source=Path(c['capture'])/'steps'/f'{frame:06d}'/'metadata.json'
                meta=read(ROOT/source)
                job=dict(c,arm=arm,output=str(directory),review_directory=str(review_dir),source=str(source),
                         start_frame=frame,phase=meta['phase'],rollback_target=result['rollback_target'])
                for k in ('old_recovery','full_input'):job.pop(k,None)
                path=OUT/'jobs'/f'{len(list((OUT/"jobs").glob("*.json")))+1:04d}_{c["case"]}_{arm}.json'
                save(path,job)
                save(OUT/'status.json',dict(phase='recovering',case=c['case'],scene=c['scene'],arm=arm,frame=frame,updated_at=now()))
                deadline=time.monotonic()+5400
                while not path.with_suffix('.done').exists():
                    check()
                    if time.monotonic()>deadline:raise TimeoutError('Simulator job exceeded 90 minutes')
                    time.sleep(1)
                summarize(cases)
        save(OUT/'finished.json',dict(time=now(),phase='complete'))
        save(OUT/'status.json',dict(phase='complete',updated_at=now()))
        summarize(cases)
    except BaseException:
        if not (OUT/'halt.json').exists():save(OUT/'halt.json',dict(stage='review_scheduler',time=now(),error=traceback.format_exc()))
        save(OUT/'status.json',dict(phase='halted',updated_at=now()))
        raise


def launch():
    pid=(1548476,1548482)[GPU]
    if (OUT/'launch.json').exists():raise RuntimeError('Run already launched')
    manifest=read(OUT/'manifest.json')
    if manifest.get('gpu',0)!=GPU or not manifest['cases']:raise RuntimeError('Incorrect GPU manifest')
    process=Path('/proc')/str(pid)
    expected=str(ROOT/'experiments/inverse_rollback/codex_tools_v001/run_20261126_08_five_goal120/simulate.py')
    if expected not in (process/'cmdline').read_bytes().replace(b'\0',b' ').decode() or (process/'cwd').resolve()!=ROOT:
        raise RuntimeError('Retained simulator ownership changed')
    target=f'gpu{GPU}:0.0'
    pane=subprocess.check_output(['tmux','-L','peng_vln_goal120_20261126','display-message','-p','-t',target,'#{pane_pid}'],text=True).strip()
    if int(pane)!=pid:raise RuntimeError('Console PID differs')
    command=(f"__import__('sys').path.insert(0,{str(ROOT)!r}); __import__('core').__path__.insert(0,{str(ROOT/'core')!r}); "
             f"__import__('runpy').run_path({str(ROOT/'core/route_ablation_sim.py')!r})['run'](env,{str(OUT)!r})")
    save(OUT/'launch.json',dict(started_at=now(),simulator_pid=pid,simulator_start_ticks=process_start_ticks(pid),gpu=GPU,
         codex_home='/mnt/nas/gezuhao/PengTianxiang/.codex',codex_binary='/mnt/nas/gezuhao/PengTianxiang/codex-bin/codex',
         proxy='http://127.0.0.1:7892',simulator_command=command))
    save(OUT/'status.json',dict(phase='starting',updated_at=now()))
    base=['tmux','-L','peng_vln_goal120_20261126','send-keys','-t',target]
    subprocess.run([*base,'-l',command],check=True);subprocess.run([*base,'Enter'],check=True)
    with (OUT/'worker.log').open('x') as log:
        child=subprocess.Popen([str(PYTHON),'-Bu',str(Path(__file__).resolve()),'--worker'],cwd=ROOT,
              stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    save(OUT/'worker_launch.json',dict(pid=child.pid,start_ticks=process_start_ticks(child.pid),started_at=now()))
    print('Started worker',child.pid,'on retained simulator',pid,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--prepare',action='store_true');p.add_argument('--launch',action='store_true');p.add_argument('--worker',action='store_true');p.add_argument('--prepare-dual',action='store_true');a=p.parse_args()
    if a.prepare:prepare()
    elif a.prepare_dual:
        if OUT!=RUN_OUT:p.error('Prepare both lanes together without a GPU selector')
        prepare_dual()
    elif a.launch:launch()
    elif a.worker:worker()
    else:p.error('Select --prepare, --launch, or --worker')
