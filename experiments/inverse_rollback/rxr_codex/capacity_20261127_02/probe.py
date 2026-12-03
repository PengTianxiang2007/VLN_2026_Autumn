"""Measure simultaneous native Habitat workers with synchronized scene changes."""
import io
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
ARCH = Path('/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn')
BASE = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
SOURCE = ROOT/'outputs/deviation_progress/rxr30_v006/run_20261127_04_astra62_10/manifest.json'
EPISODES = ['837', '8272', '3420', '10847', '1504', '99', '6858', '8427', '697', '4379']
# Includes all eight scenes. Lane 8 and lane 9 use different episodes in the
# two largest scenes. Offsets require a real scene change at each transition.
CG = Path('/sys/fs/cgroup/memory')


def save(path, data):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(data, indent=2))
    temp.replace(path)


def read(path):
    return json.loads(path.read_bytes())


def protocol(target):
    stages = [(f'warm{n}', n, 12, 0) for n in (6, 8) if n < target]
    return stages + [(f'hold{k+1}', target, 60, shift) for k,shift in enumerate((0,3,6))]


def gpu_sample():
    row = subprocess.check_output(['nvidia-smi','-i','0','--query-gpu=memory.used,memory.free,temperature.gpu,utilization.gpu','--format=csv,noheader,nounits'],text=True)
    return [int(x) for x in row.split(',')]


def worker(out, target, lane):
    import habitat
    import rxr_dataset
    from habitat_extensions import measures
    from habitat_baselines.config.default import get_config
    import numpy as np
    from PIL import Image

    source=read(SOURCE)
    picks=[EPISODES[(lane+shift)%len(EPISODES)] for shift in (0,3,6)]
    data={eid:read(Path(source['dataset'])/(eid+'.json')) for eid in picks}
    cfg=get_config(str(ARCH/'backbone/streamvln/config/vln_rxr.yaml'))
    with habitat.config.read_write(cfg):
        cfg.habitat.simulator.habitat_sim_v0.gpu_device_id=0
    ds=habitat.make_dataset(cfg.habitat.dataset.type,config=cfg.habitat.dataset)
    episodes={ep.episode_id:ep for ep in ds.episodes if ep.episode_id in picks}
    ds.episodes=[episodes[eid] for eid in picks]
    with habitat.Env(config=cfg,dataset=ds) as env:
        env.seed(100)
        for name,n,seconds,shift in protocol(target):
            if lane>=n:
                continue
            eid=EPISODES[(lane+shift)%len(EPISODES)]
            case=data[eid]
            env.current_episode=episodes[eid]
            env.reset()
            sequence=case['frames']
            frames=[sequence[i] for i in (0,len(sequence)//2,len(sequence)-1)]
            expected=[np.array(Image.open(Path(source['image_root'])/frame['path']).convert('RGB')) for frame in frames]
            prefix=out/f'{name}-{lane}'
            save(prefix.with_suffix('.ready'),dict(pid=os.getpid(),episode=eid,scene=case['scene']))
            deadline=time.monotonic()+240
            while not (out/(name+'.go')).exists():
                if time.monotonic()>deadline or (out/'stop').exists():return
                time.sleep(.08)
            count=0
            worst_error=longest=0.
            start=last=time.monotonic()
            while time.monotonic()-start<seconds:
                index=count%len(frames)
                pose=frames[index]['pose']
                env.sim.set_agent_state(pose['xyz'],pose['quaternion_xyzw'])
                obs=env.sim.get_sensor_observations()
                rgb=obs['rgb'][:,:,:3]
                assert rgb.shape==(480,640,3) and obs['depth'].shape[:2]==(480,640)
                worst_error=max(worst_error,float(np.abs(rgb.astype('int16')-expected[index]).mean()))
                action=2 if count%2==0 else 3
                moved=env.step(action)
                buf=io.BytesIO()
                Image.fromarray(moved['rgb'][:,:,:3]).save(buf,format='PNG')
                (out/f'latest-{lane}.png').write_bytes(buf.getvalue())
                count+=1
                now=time.monotonic()
                longest=max(longest,now-last)
                last=now
                time.sleep(max(0,min(.25,start+count*.25-now)))
            elapsed=time.monotonic()-start
            save(prefix.with_suffix('.done'),dict(scene=case['scene'],case=eid,count=count,elapsed=elapsed,start=start,
                       end=start+elapsed,max_gap=longest,max_mae=worst_error))
        while not (out/'stop').exists() and time.monotonic()<deadline+300:time.sleep(.15)


def test(target):
    sys.path.insert(0,str(ARCH))
    from core.paths import model_environment,model_python
    env=model_environment('streamvln')
    env.pop('CUDA_VISIBLE_DEVICES',None)
    env['CUDA_DEVICE_ORDER']='PCI_BUS_ID'
    out=BASE/f'target{target}'
    out.mkdir(exist_ok=False,parents=True)
    baseline=gpu_sample()
    if baseline[0]>128:raise RuntimeError('GPU0 occupied')
    save(out/'manifest.json',dict(episodes=EPISODES,stages=protocol(target),gpu=0,seed=100,baseline=baseline,
         git_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()))
    shutil.copy2(__file__,out/'probe.py')
    workers=[]
    def on_signal(signum,frame):raise InterruptedError(signum)
    signal.signal(signal.SIGTERM,on_signal)
    try:
        for name,n,seconds,shift in protocol(target):
            used=temperature=0
            free=baseline[1]
            def wait(kind,timeout):
                nonlocal used,free,temperature
                start=time.monotonic()
                paths=[out/f'{name}-{i}.{kind}' for i in range(n)]
                while True:
                    for i,proc in enumerate(workers):
                        if proc.poll() is not None:raise RuntimeError(f'lane {i} exited {proc.returncode}')
                    mem,available,t,util=gpu_sample()
                    used=max(used,mem);free=min(free,available);temperature=max(temperature,t)
                    with (out/'resource.jsonl').open('a') as f:
                        f.write(json.dumps(dict(time=time.time(),stage=name,kind=kind,used_mib=mem,free_mib=available,temperature=t,util=util,
                                cgroup_bytes=int((CG/'memory.usage_in_bytes').read_text())))+'\n')
                    if all(path.exists() for path in paths):return [read(path) for path in paths]
                    if time.monotonic()-start>timeout:raise TimeoutError(f'{name}.{kind}')
                    time.sleep(1)
            for lane in range(len(workers),n):
                with (out/f'lane{lane}.log').open('xb') as log:
                    workers.append(subprocess.Popen([str(model_python('streamvln')),'-Bu',__file__,str(target),str(lane)],
                        env=env,cwd=ARCH/'backbone/streamvln',stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT))
            wait('ready',240)
            (out/(name+'.go')).touch()
            print(name,n,'ready',flush=True)
            reports=wait('done',seconds+35)
            overlap=min(r['end'] for r in reports)-max(r['start'] for r in reports)
            gap=max(r['max_gap'] for r in reports)
            mae=max(r['max_mae'] for r in reports)
            slowest=min(r['count']/r['elapsed'] for r in reports)
            passed=overlap>=seconds-2 and gap<=5 and mae<=5 and min(r['count'] for r in reports)>=seconds*3
            result=dict(n=n,stable=passed,overlap_s=overlap,max_gap_s=gap,worst_rgb_mae=mae,slowest_hz=slowest,
                        cycles=sum(r['count'] for r in reports),peak_gpu_mib=used,min_free_mib=free,max_temp_c=temperature)
            save(out/(name+'.json'),result)
            print(name,result,flush=True)
            if not passed:raise RuntimeError(f'{name} missed stability criteria')
    finally:
        (out/'stop').touch()
        for p in workers:
            try:p.wait(5)
            except subprocess.TimeoutExpired:
                p.terminate()
                try:p.wait(5)
                except subprocess.TimeoutExpired:p.kill();p.wait()
        released=gpu_sample()
        print('after cleanup',released,flush=True)
        save(out/'cleanup.json',dict(gpu=released,returncodes=[p.returncode for p in workers]))


if __name__=='__main__':
    target=int(sys.argv[1])
    if not 1<=target<=10:raise ValueError(target)
    if len(sys.argv)==3:worker(BASE/f'target{target}',target,int(sys.argv[2]))
    else:test(target)
