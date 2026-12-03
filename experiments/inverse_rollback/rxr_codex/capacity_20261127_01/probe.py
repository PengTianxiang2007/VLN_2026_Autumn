import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
ARCH = Path('/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn')
MANIFEST = ROOT/'outputs/deviation_progress/rxr30_v006/run_20261127_04_astra62_10/manifest.json'
IDS = ['837','8272','3420','10847']


def save(name, value):
    path = OUT/name
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, indent=2))
    tmp.replace(path)


def worker(eid):
    import habitat
    import rxr_dataset
    from habitat_extensions import measures
    from habitat_baselines.config.default import get_config
    import numpy as np
    from PIL import Image
    settings = json.loads(MANIFEST.read_text())
    case = json.loads((Path(settings['dataset'])/(eid+'.json')).read_text())
    frames = case['frames']
    frames = [frames[i] for i in (0,len(frames)//2,len(frames)-1)]
    cfg = get_config(str(ARCH/'backbone/streamvln/config/vln_rxr.yaml'))
    with habitat.config.read_write(cfg):
        cfg.habitat.simulator.habitat_sim_v0.gpu_device_id = 0
    ds = habitat.make_dataset(cfg.habitat.dataset.type, config=cfg.habitat.dataset)
    ds.episodes = [e for e in ds.episodes if e.episode_id == eid]
    assert len(ds.episodes)==1
    with habitat.Env(config=cfg,dataset=ds) as env:
        env.seed(100)
        env.reset()
        expected = [np.array(Image.open(Path(settings['image_root'])/f['path']).convert('RGB')) for f in frames]
        def render(i):
            pose = frames[i]['pose']
            env.sim.set_agent_state(pose['xyz'],pose['quaternion_xyzw'])
            obs = env.sim.get_sensor_observations()
            rgb = obs['rgb'][:,:,:3]
            assert rgb.shape==(480,640,3) and obs['depth'].shape[:2]==(480,640)
            return float(np.abs(rgb.astype('int16')-expected[i]).mean())
        initial_error = render(0)
        assert initial_error <= 5,initial_error
        save(eid+'.ready.json',dict(scene=case['scene'],pid=os.getpid()))
        for n in ((3,4) if eid!=IDS[-1] else (4,)):
            wait_until=time.monotonic()+300
            while not (OUT/f'start{n}').exists():
                if time.monotonic()>wait_until:raise TimeoutError(n)
                time.sleep(.08)
            count=0
            worst=0
            start=time.time()
            while time.time()-start<6:
                worst=max(worst,render(count%len(frames)))
                count+=1
            assert count>=3 and worst<=5,(count,worst)
            save(f'{eid}.{n}.json',dict(count=count,start=start,end=time.time(),max_rgb_mae=worst))
        while not (OUT/'release').exists() and time.monotonic()<wait_until:time.sleep(.1)


def device():
    raw=subprocess.check_output(['nvidia-smi','-i','0','--query-gpu=memory.used,memory.free','--format=csv,noheader,nounits'],text=True)
    return [int(x) for x in raw.split(',')]


def main():
    sys.path.insert(0,str(ARCH))
    from core.paths import model_environment,model_python
    env=model_environment('streamvln')
    env.pop('CUDA_VISIBLE_DEVICES',None)
    env['CUDA_DEVICE_ORDER']='PCI_BUS_ID'
    OUT.mkdir(parents=True,exist_ok=False)
    baseline=device()
    assert baseline[0]<128,baseline
    workers={}
    def stop(signum,frame): raise KeyboardInterrupt()
    signal.signal(signal.SIGTERM,stop)
    registry=dict(baseline=baseline,seed=100,episodes=IDS,source=str(HERE/'probe.py'),git_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip())
    save('manifest.json',registry)
    try:
        for n in (3,4):
            used,free=0,baseline[1]
            def wait(files):
                nonlocal used,free
                deadline=time.monotonic()+240
                while True:
                    m=device();used=max(m[0],used);free=min(m[1],free)
                    for k,v in workers.items():
                        if v.poll() is not None:raise RuntimeError(f'{k} exited {v.returncode}')
                    if all(f.exists() for f in files):return
                    if time.monotonic()>deadline:raise TimeoutError(files)
                    time.sleep(.4)
            for eid in IDS[:n]:
                if eid not in workers:
                    with (OUT/(eid+'.log')).open('xb') as log:
                        workers[eid]=subprocess.Popen([str(model_python('streamvln')),'-Bu',__file__,eid],
                              cwd=ARCH/'backbone/streamvln',env=env,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
            wait([OUT/(k+'.ready.json') for k in workers])
            (OUT/f'start{n}').touch()
            files=[OUT/f'{k}.{n}.json' for k in workers]
            wait(files)
            reports=[json.loads(f.read_text()) for f in files]
            overlap=min(x['end'] for x in reports)-max(x['start'] for x in reports)
            assert overlap>4,overlap
            summary=dict(processes=n,overlap_seconds=overlap,frames=sum(x['count'] for x in reports),
                         peak_observed_gpu_mib=used,min_free_mib=free,max_rgb_mae=max(x['max_rgb_mae'] for x in reports))
            save(f'stage{n}.json',summary)
            print(summary,flush=True)
    finally:
        (OUT/'release').touch()
        for proc in workers.values():
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
        print('after cleanup',device(),flush=True)


if __name__=='__main__':
    if len(sys.argv)>1:worker(sys.argv[1])
    else:main()
