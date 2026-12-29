"""Run and release the NavGPT3 service and Habitat on one selected GPU."""
import os, signal, socket, subprocess, sys, time
from urllib.request import ProxyHandler,build_opener
from paths import BASE, HERE, MODEL, OUT, UPSTREAM, now, read, save
import json
def launch():
    idx,uuid=sys.argv[1:3]
    env={k:v for k,v in os.environ.items() if 'proxy' not in k.lower() and k not in ('HF_TOKEN','MODELSCOPE_API_TOKEN','RECOVERY_API_KEY','OPENAI_API_KEY','VIRTUAL_ENV')}
    cache=BASE/'resources/cache/navgpt3'
    env.update(CUDA_VISIBLE_DEVICES=uuid,CUDA_DEVICE_ORDER='PCI_BUS_ID',NAVGPT_GPU_DEVICE_ID='0',
               PYTHONPATH=str(UPSTREAM),PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1',
               OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',HF_HUB_OFFLINE='1',
               TRANSFORMERS_OFFLINE='1',HF_HOME=str(cache/'hf'),TORCH_HOME=str(cache/'torch'),XDG_CACHE_HOME=str(cache),
               TMPDIR=str(BASE/'env/tmp'),NUMBA_CACHE_DIR=str(cache/'numba'),MPLCONFIGDIR=str(cache/'mpl'),
               CUDA_CACHE_PATH=str(cache/'cuda'),TRITON_CACHE_DIR=str(cache/'triton'),NAVGPT_ATTN_IMPLEMENTATION='sdpa',
               MAGNUM_LOG='quiet',HABITAT_SIM_LOG='quiet',NO_PROXY='*',no_proxy='*',TOKENIZERS_PARALLELISM='false')
    env.setdefault('__EGL_VENDOR_LIBRARY_DIRS','/etc/glvnd/egl_vendor.d:/usr/share/glvnd/egl_vendor.d')
    cache.mkdir(parents=True,exist_ok=True)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    url=f'http://127.0.0.1:{port}'
    cfg=dict(model_path=str(MODEL),host='127.0.0.1',port=port,max_nav_vis_tokens=3072,frame_cache='precompute',result_path=str(OUT/'service'))
    script='import json,sys;from navgpt.vla.api import main;main(json.loads(sys.argv[1]))'
    start=time.perf_counter();record=dict(started_at=now(),gpu=int(idx),gpu_uuid=uuid,port=port)
    save(OUT/'batch.json',record)
    worker=None
    with (OUT/'service.log').open('a') as log:
        service=subprocess.Popen([str(BASE/'env/navgpt3/bin/python'),'-Bu','-c',script,json.dumps(cfg)],env=env,stdout=log,stderr=subprocess.STDOUT)
        try:
            local=build_opener(ProxyHandler({}))
            last_log_size = os.fstat(log.fileno()).st_size
            last_progress = start
            while True:
                if service.poll() is not None:raise RuntimeError('Model service exited. See service.log')
                log_size = os.fstat(log.fileno()).st_size
                if log_size != last_log_size:
                    last_log_size = log_size
                    last_progress = time.perf_counter()
                elif time.perf_counter() - last_progress > 1200:
                    raise TimeoutError('Model service startup produced no log progress for 20 minutes')
                try:
                    with local.open(url+'/info',timeout=2) as resp: meta=json.load(resp)
                    if meta.get('model_version')!=MODEL.name or meta.get('cuda_visible_devices')!=uuid:
                        raise RuntimeError('Service identity differs')
                    break
                except OSError:time.sleep(2)
            record.update(service_ready_at=now(),model_startup_s=time.perf_counter()-start);save(OUT/'batch.json',record)
            with (OUT/'rollout.log').open('a') as navlog:
                worker=subprocess.Popen([str(BASE/'env/streamvln/bin/python'),'-Bu',str(HERE/'rollout.py'),url],env=env,stdout=navlog,stderr=subprocess.STDOUT)
                while worker.poll() is None:
                    if service.poll() is not None:raise RuntimeError('Lost model service')
                    time.sleep(2)
                if worker.returncode:raise RuntimeError('Evaluation interrupted. See rollout.log')
            assert read(OUT/'summary.json')['scored']==300
            record['phase']='completed'
        except BaseException as exc:
            record.update(phase='interrupted',error=str(exc));raise
        finally:
            for proc in (worker,service):
                if proc is not None and proc.poll() is None:
                    proc.terminate()
                    try:proc.wait(timeout=15)
                    except subprocess.TimeoutExpired:proc.kill();proc.wait()
            record.update(finished_at=now(),batch_wall_s=time.perf_counter()-start);save(OUT/'batch.json',record)
if __name__=='__main__':
    signal.signal(signal.SIGTERM,lambda *_:sys.exit(143))
    launch()
