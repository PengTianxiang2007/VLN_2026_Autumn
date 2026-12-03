"""Scene-affine, 2 x 20-slot four-arm RxR campaign. Only alarms start Habitat."""
import collections
import json
import os
from pathlib import Path
import runpy
import shutil
import signal
import subprocess
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts import run_rxr_recovery as recovery
from core.codex_client import now, save, sha256

ARCH=recovery.ARCH
FULL_SOL_HIGH = os.environ.get('RXR30_FULL_SOL_HIGH') == '1'
PLAIN_SOL_HIGH = os.environ.get('RXR30_PLAIN_SOL_HIGH') == '1'
QWEN_FULL = os.environ.get('RXR30_QWEN_FULL') == '1'
if sum((PLAIN_SOL_HIGH, FULL_SOL_HIGH, QWEN_FULL)) > 1:
    raise ValueError('Choose a single campaign')
SOL_HIGH = FULL_SOL_HIGH or PLAIN_SOL_HIGH
RUN_NAME = 'run_20261127_01'
if QWEN_FULL:
    RUN_NAME = 'run_20261130_02_qwen_codex_full'
elif FULL_SOL_HIGH:
    RUN_NAME = 'run_20261127_02_sol_high'
elif PLAIN_SOL_HIGH:
    RUN_NAME = 'run_20261127_03_sol_high_plain'
REL=Path('recovery_ablation/rxr30')/RUN_NAME
OUT, REC=ROOT/'outputs'/REL,ROOT/'experiments'/REL
OLD_REVIEW=recovery.REV
OLD_RUN=recovery.OUT
SNAP=ROOT/'outputs/crossing_analysis/rxr_seed2_400/run_20261123_01/exports/sampler_v002_active_20261127_01/sampling.json'
ARMS=(('plain',) if PLAIN_SOL_HIGH else ('full',)) if SOL_HIGH else ('full','terminal','uniform','plain')
SLOTS=15 if SOL_HIGH else 20
if QWEN_FULL:
    ARMS=('full',)
    SLOTS=1
read=recovery.read


def taskdir(arm,eid):
    return OUT/'cases'/eid/arm


def reviewdir(arm,eid,manifest):
    if arm in ('full','plain') and 'shared_detection_root' in manifest:
        return Path(manifest['shared_detection_root'])/'cases'/eid/'full/detection'
    if arm in ('full','plain') and eid in manifest['reused']:
        return OLD_REVIEW/eid
    return taskdir('full' if arm=='plain' else arm,eid)/'detection'


def baseline(folder,original,source):
    save(folder/'score.json',dict(**original,original=original,source=source,triggered=False))


def prepare():
    old=read(OLD_REVIEW/'manifest.json')
    old_run=read(OLD_RUN/'manifest.json')
    reused=[] if SOL_HIGH or QWEN_FULL else list(old['cases'])
    candidates={r['episode_id']:r['candidates'] for r in read(SNAP)['cases']}
    assert len(candidates)==30 and len(old['cases'])==10
    scores={str(r['episode_id']):{k:r[k] for k in ('success','spl')} for r in
            map(json.loads,(Path(old['image_root'])/'result.json').read_text().splitlines())}
    cases={}
    by_scene=collections.defaultdict(list)
    for eid,raw in candidates.items():
        d=read(Path(old['dataset'])/(eid+'.json'))
        assert d['episode_id']==eid and d['frames'][-1]['terminal']
        cases[eid]=dict(scene=d['scene'],end=d['frames'][-1]['frame'],original=scores[eid])
        by_scene[d['scene']].append(eid)
        if eid in old['cases']:
            assert old['cases'][eid]==raw and old_run['cases'][eid]['original']==scores[eid]
    loads=[0,0]
    for scene,ids in sorted(by_scene.items(),key=lambda pair:-len(pair[1])):
        gpu=loads.index(min(loads));loads[gpu]+=len(ids)
        for eid in ids:cases[eid]['gpu']=gpu
    OUT.mkdir(parents=True,exist_ok=False)
    (OUT/'workers').mkdir()
    for eid in cases:
        for arm in ARMS:taskdir(arm,eid).mkdir(parents=True)
        if eid in reused:
            r=read(OLD_REVIEW/eid/'outcome.json')
            if r['rollback_target']:
                previous=read(OLD_RUN/eid/'result.json')
                save(taskdir('full',eid)/'score.json',dict(**previous,source=str(OLD_RUN/eid/'result.json'),triggered=True))
            else:
                for arm in ('full','plain'):
                    baseline(taskdir(arm,eid),scores[eid],'shared full decision: no alarm')
    manifest=dict(dataset=old['dataset'],image_root=old['image_root'],cases=candidates,episodes=cases,
                  reused=reused,model='gpt-6.2-sol' if SOL_HIGH else 'gpt-6.2-astra',effort='high' if SOL_HIGH else 'medium',cap=240,slots_per_gpu=SLOTS,
                  seed=100,arms=ARMS,sampling=str(SNAP),sampling_sha256=sha256(SNAP),git=subprocess.check_output(
                      ['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),created=now())
    if QWEN_FULL:
        manifest.update(model='route53-qwen27b', provider='qwen_local', review_call_seconds=900, review_total_seconds=1800,
                        homes={str(g):f'/mnt/nas/gezuhao/PengTianxiang/codex-qwen27b/gpu{g}/home' for g in (0,1)},
                        endpoints={'0':'http://127.0.0.1:41993/v1', '1':'http://127.0.0.1:49049/v1'})
    if PLAIN_SOL_HIGH:
        upstream=OUT.parent/'run_20261127_02_sol_high'
        reference=read(upstream/'manifest.json')
        assert reference['arms']==['full'] and not reference['reused']
        for k in ('model','effort','seed','cap','sampling_sha256','episodes','cases','image_root','dataset'):
            assert manifest[k]==reference[k], k
        manifest['shared_detection_root']=str(upstream)
        manifest['shared_manifest_sha256']=sha256(upstream/'manifest.json')
    source=OUT/'source'
    for f in (Path(__file__),ROOT/'scripts/rxr_ablation_reviews.py',ROOT/'scripts/run_rxr10_checkpoint_review.py',
              ROOT/'scripts/run_rxr_recovery.py',ROOT/'scripts/vlnverse_robot_mcp.py',
              *((REC/'plain_prompt.txt',) if 'plain' in ARMS else ()),
              *((REC/'terminal_prompt.txt',) if 'terminal' in ARMS else ()),
              recovery.REC/'prompt.txt',ROOT/'core/codex_checkpoint_review.py',ROOT/'core/codex_deviation_review.py',
              ROOT/'core/codex_serial_guard.py',ROOT/'core/codex_client.py'):
        dest=source/f.relative_to(ROOT)
        dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,dest)
    if QWEN_FULL:
        shutil.copyfile(ROOT/'scripts/rxr_qwen_responses.py', source/'scripts/rxr_qwen_responses.py')
        for gpu,home in manifest['homes'].items():
            shutil.copyfile(Path(home)/'config.toml',source/f'qwen_gpu{gpu}.toml')
        manifest['source_sha256']={str(p.relative_to(source)):sha256(p) for p in source.rglob('*') if p.is_file()}
    save(OUT/'manifest.json',manifest);save(REC/'manifest.json',manifest)
    with (OUT/'scheduler.log').open('xb') as stream:
        proc=subprocess.Popen([sys.executable,'-Bu',__file__,'schedule'],cwd=ROOT,stdin=subprocess.DEVNULL,
                              stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
    save(OUT/'supervisor.json',dict(pid=proc.pid,time=now()))
    print('scheduler',proc.pid,'GPU partitions',loads)


def create_env(manifest,eid,gpu, *, episode_step_limit=None):
    import habitat
    import rxr_dataset
    from habitat_extensions import measures
    from habitat_baselines.config.default import get_config
    cfg=get_config(str(ARCH/'backbone/streamvln/config/vln_rxr.yaml'))
    with habitat.config.read_write(cfg):
        cfg.habitat.simulator.habitat_sim_v0.gpu_device_id=gpu
        if episode_step_limit is None:
            episode_step_limit = max(500, max(c['end'] for c in manifest['episodes'].values()) + 241)
        cfg.habitat.environment.max_episode_steps = episode_step_limit
    ds=habitat.make_dataset(cfg.habitat.dataset.type,config=cfg.habitat.dataset)
    episodes={e.episode_id:e for e in ds.episodes if e.episode_id in manifest['episodes']}
    ds.episodes=[episodes[eid]]
    env=habitat.Env(config=cfg,dataset=ds)
    env.seed(100)
    return env,episodes


def launch_judge(arm,eid):
    python=ARCH/'.runtime/crossing_vllm27/bin/python'
    subprocess.run([str(python),'-Bu',__file__,'judge',arm,eid],stdin=subprocess.DEVNULL,check=True)


def process_job(manifest,arm,eid,gpu,engine):
    c=manifest['episodes'][eid]
    dest=taskdir(arm,eid)
    det=reviewdir(arm,eid,manifest)
    save(dest/'activity.json',dict(stage='offline_review',gpu=gpu,pid=os.getpid(),utc=now()))
    if not (det/'outcome.json').exists():
        if arm=='plain':raise RuntimeError('Shared full decision missing')
        launch_judge(arm,eid)
    outcome=read(det/'outcome.json')
    frame=outcome['alarm_available_frame']
    if frame is None:
        baseline(dest,c['original'],'original:no_alarm')
        return
    if arm in ('full','plain'):
        final=read(det/'review/result.json')['deviation_reviews'][-1]
        parent=final['thread_id']
        expected_turn=final['turn']
    else:
        parent=outcome['thread_id']
        expected_turn=outcome['turn']
    sessiondir=det/'review/codex' if arm in ('full','plain') else det/'codex'
    session=read(sessiondir/'session.json')
    assert session['thread_id']==parent and session['turns']==expected_turn
    assert (session['config']['model'],session['config']['reasoning_effort'])==(manifest['model'],manifest['effort'])
    if arm=='full':
        prompt=(recovery.REC/'prompt.txt').read_text().format(checkpoint=outcome['rollback_target'])
    else:
        prompt=(REC/'plain_prompt.txt').read_text()
    d=read(Path(manifest['dataset'])/(eid+'.json'))
    f=d['frames'][frame]
    case=dict(episode_id=eid,alarm_available_frame=frame,pose=f['pose'],image=str(Path(manifest['image_root'])/f['path']),
              original=c['original'],parent=parent,recovery_prompt=prompt,model=manifest['model'],effort=manifest['effort'])
    if 'homes' in manifest:
        case['codex_home']=manifest['homes'][str(gpu)]
        assert session['config']['home']==case['codex_home']
    save(dest/'fork_input.json',dict(parent=parent,turn=expected_turn,frame=frame,arm=arm,detection=str(det),prompt=prompt,model=manifest['model'],effort=manifest['effort']))
    save(dest/'activity.json',dict(stage='habitat_recovery',gpu=gpu,pid=os.getpid(),frame=frame,utc=now()))
    if not engine:
        env,episodes=create_env(manifest,eid,gpu)
        engine.update(env=env,episodes=episodes)
    for attempt in (1,2):
        run=dest/f'recovery{attempt}'
        run.mkdir()
        try:
            recovery.run_case(engine['env'],engine['episodes'][eid],case,run)
            break
        except RuntimeError as exc:
            if attempt==2 or 'Codex fork exited' not in str(exc) or (run/'calls.jsonl').exists():raise
            (run/'error.txt').write_text(traceback.format_exc())
    result=read(run/'result.json')
    save(dest/'score.json',dict(**result,source=str(run/'result.json'),triggered=True))


def lane(gpu,index):
    # Limit the inherited native thread pools when 40 CLI/renderer stacks coexist.
    cpus=sorted(os.sched_getaffinity(0))
    offset=2*(2*index+gpu)
    os.sched_setaffinity(0,{cpus[offset%len(cpus)],cpus[(offset+1)%len(cpus)]})
    manifest=read(OUT/'manifest.json')
    engine={}
    def close():
        if engine:engine.pop('env').close();engine.clear()
    def stop(signum,frame):raise KeyboardInterrupt()
    signal.signal(signal.SIGTERM,stop)
    try:
        for line in sys.stdin:
            job=json.loads(line)
            if job=='close':close();continue
            arm,eid=job
            try:process_job(manifest,arm,eid,gpu,engine)
            except Exception:
                message=traceback.format_exc()
                print(message,flush=True)
                save(taskdir(arm,eid)/'technical.json',dict(utc=now(),error=message))
                close()
    finally:close()


def summarize(manifest,active,scored,errors):
    report={}
    for arm in ARMS:
        rows=[r for (a,eid),r in scored.items() if a==arm]
        n=len(rows)
        original=[r['original'] for r in rows]
        def metrics(records):
            return dict(success=sum(r['success'] for r in records),scored=n,
                        sr=sum(r['success'] for r in records)/n if n else None,
                        average_spl=sum(r['spl'] for r in records)/n if n else None)
        report[arm]=dict(current=metrics(rows),original=metrics(original),technical=[eid for a,eid in errors if a==arm])
    save(OUT/'summary.json',dict(time=now(),active=active,arms=report))


def schedule():
    m=read(OUT/'manifest.json')
    jobs=[(arm,eid) for eid in m['episodes'] for arm in ARMS]
    todo=set(jobs);scored={};errors=set()
    workers={};busy={};last_scene={};cold=set()
    counts=collections.Counter()
    paths=runpy.run_path(str(ARCH/'core/paths.py'))
    env=paths['model_environment']('streamvln')
    env.pop('CUDA_VISIBLE_DEVICES',None)
    env.update(CUDA_DEVICE_ORDER='PCI_BUS_ID',RAYON_NUM_THREADS='2',OMP_NUM_THREADS='2',
               MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',TOKENIZERS_PARALLELISM='false')
    ids=[(g,i) for i in range(SLOTS) for g in (0,1)]
    def start(key):
        gpu,i=key
        with (OUT/'workers'/f'{gpu}-{i}.log').open('ab') as log:
            return subprocess.Popen([str(paths['model_python']('streamvln')),'-Bu',__file__,'lane',str(gpu),str(i)],
                   env=env,cwd=ARCH/'backbone/streamvln',stdin=subprocess.PIPE,stdout=log,stderr=subprocess.STDOUT,text=True)
    def finished(job):
        a,e=job;d=taskdir(a,e)
        if (d/'score.json').exists():
            scored[job]=read(d/'score.json')
        elif (d/'technical.json').exists():errors.add(job)
        else:return False
        return True
    def stop(signum,frame):raise KeyboardInterrupt()
    signal.signal(signal.SIGTERM,stop)
    try:
        todo={job for job in todo if not finished(job)}
        for key in ids:
            workers[key]=start(key)
            time.sleep(.09)
        save(OUT/'workers.json',{f'{g}-{i}':p.pid for (g,i),p in workers.items()})
        last_update=0
        while todo or busy:
            for key,job in list(busy.items()):
                if finished(job):del busy[key]
                elif workers[key].poll() is not None:
                    save(taskdir(*job)/'technical.json',dict(error='Worker exited unexpectedly',code=workers[key].returncode,utc=now()))
                    errors.add(job);del busy[key]
            for job in list(todo):
                a,e=job
                upstream_failed = PLAIN_SOL_HIGH and (reviewdir('full',e,m).parent/'technical.json').exists()
                if a in ('plain','uniform') and (('full',e) in errors or upstream_failed) and not (reviewdir('full',e,m)/'outcome.json').exists():
                    save(taskdir(*job)/'technical.json',dict(error='Full detection unavailable',utc=now()))
                    errors.add(job);todo.remove(job)
            for key,p in list(workers.items()):
                if key in busy:continue
                gpu,i=key
                available=[(a,e) for a,e in todo if m['episodes'][e]['gpu']==gpu and
                        (a not in ('plain','uniform') or (reviewdir('full',e,m)/'outcome.json').exists())]
                if not available:
                    if key not in cold and p.poll() is None:
                        p.stdin.write('"close"\n');p.stdin.flush();cold.add(key)
                    continue
                def priority(job):
                    a,e=job
                    return (last_scene.get(key)!=m['episodes'][e]['scene'],counts[gpu,a],ARMS.index(a),int(e))
                job=min(available,key=priority)
                if p.poll() is not None:
                    p=workers[key]=start(key)
                p.stdin.write(json.dumps(job)+'\n');p.stdin.flush()
                todo.remove(job);busy[key]=job;cold.discard(key)
                a,e=job;counts[gpu,a]+=1;last_scene[key]=m['episodes'][e]['scene']
            if time.monotonic()-last_update>=4 or not (todo or busy):
                summarize(m,{f'{g}-{i}':job for (g,i),job in busy.items()},scored,errors)
                last_update=time.monotonic()
            time.sleep(.75)
    finally:
        for p in workers.values():
            if p.poll() is None:p.stdin.close()
        for p in workers.values():
            try:p.wait(20)
            except subprocess.TimeoutExpired:p.terminate()
    save(OUT/'completion.json',dict(time=now(),scored=len(scored),technical=sorted(errors)))


if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='launch':prepare()
    elif mode=='schedule':schedule()
    elif mode=='lane':lane(int(sys.argv[2]),int(sys.argv[3]))
    elif mode=='judge':
        from scripts.rxr_ablation_reviews import judge
        arm,eid=sys.argv[2:4]
        m=read(OUT/'manifest.json')
        dest=reviewdir(arm,eid,m)
        dest.mkdir(parents=True,exist_ok=True)
        judge(arm,eid,m,dest,reviewdir('full',eid,m))
