"""Start one managed pair with the published Spotter driver and per-run child ownership."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import time
from urllib.request import build_opener, ProxyHandler

project=Path(__file__).resolve().parents[4]
run=project/'outputs/spotter/run_20261128_02'
setup=run.parent/'run_20261128_01'
spotter=setup/'Spotter'
cosmos=setup/'cosmos-policy'
resources=Path('/mnt/nas/gezuhao/shared_dataset/Resource_Peng')
sim_python=Path('/tmp/spotter-3112-20261128-01-sim/bin/python')
qwen_python=Path('/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn/.runtime/crossing_vllm27/bin/python')
weights=resources/'models/Cosmos-Policy-RoboCasa-Predict2-2B/Cosmos-Policy-RoboCasa-Predict2-2B.pt'
adapter=Path(__file__).with_name('robocasa_rpc.py')
control=os.environ.get('SPOTTER_CONTROL') == '1'
run_id='spotter_20261128_02' + ('_control' if control else '_pair')
specs=(Path(__file__).parent/'cases.txt').read_text()
gpu=os.environ.get('SPOTTER_POLICY_GPU','0')
trace=run/(run_id+'-lifecycle.jsonl')
def event(stage):
    with trace.open('a') as f:
        print(json.dumps(dict(time=time.time(), stage=str(stage))),file=f)

policy_port=48802 if control else 48803
qwen_port=48302
sim_port=48452 if control else 48453
lane=sim_port-8450
opener=build_opener(ProxyHandler({}))
common=dict(os.environ,SPOTTER_TIMING_DIR=str(run),CUDA_HOME=str(sim_python.parent.parent/'lib/python3.10/site-packages/nvidia'),HF_HOME=str(resources/'cache/spotter_20261128_01'),HF_HUB_OFFLINE='1',
            TRANSFORMERS_OFFLINE='1',PYTHONPATH=os.pathsep.join(map(str,[Path(__file__).parent.resolve(),spotter,cosmos,setup/'robocasa'])),
            OMP_NUM_THREADS='4',MKL_NUM_THREADS='4',OPENBLAS_NUM_THREADS='4',NO_PROXY='localhost,127.0.0.1',
            no_proxy='localhost,127.0.0.1',MUJOCO_GL='egl',PYOPENGL_PLATFORM='egl')
for name in ('http_proxy','https_proxy','HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','all_proxy'):
    common.pop(name,None)

def child(stack,args,env,cwd,log):
    event('launch '+log)
    stream=stack.enter_context((run/log).open('a'))
    proc=subprocess.Popen(args,env=env,cwd=cwd,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
    def cleanup():
        if proc.poll() is None:
            os.killpg(proc.pid,signal.SIGTERM)
            try:proc.wait(timeout=45)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid,signal.SIGKILL)
                proc.wait()
    stack.callback(cleanup)
    return proc

def ready(proc,port):
    deadline=time.monotonic()+1200
    while proc.poll() is None and time.monotonic()<deadline:
        try:
            with opener.open(f'http://127.0.0.1:{port}/health',timeout=3) as resp:
                if resp.status==200:
                    event(f'ready {port}');return
        except OSError:time.sleep(4)
    raise RuntimeError(f'service on {port} failed to become ready; exit={proc.poll()}')

def start_sim(stack,index):
    return child(stack,[sim_python,'-u',Path(__file__).with_name('robocasa_sim.py').resolve(),
                 '--host','127.0.0.1','--cuda-device',gpu,'--port',str(sim_port),'--port-tries','1',
                 '--output-dir',str(run/f'{run_id}-sim-{index}'),'--run-id',f'{run_id}-{index}',
                 '--debug-resets','0','--step-budget-scale','1.8','--policy-family','cosmos',
                 '--policy-endpoint',f'http://127.0.0.1:{policy_port}'],dict(common,MAX_RESETS='0'),cosmos,f'{run_id}-sim-{index}.log')

def execute():
    for port in [policy_port,qwen_port,sim_port]:
        with socket.socket() as sock:sock.bind(('127.0.0.1',port))
    required={int(gpu):14000}
    if not control: required[1-int(gpu)]=43000
    event('waiting for available GPU')
    while True:
        cards=subprocess.check_output(['nvidia-smi','--query-gpu=index,uuid,memory.free,utilization.gpu','--format=csv,noheader,nounits'],text=True)
        busy=subprocess.check_output(['nvidia-smi','--query-compute-apps=gpu_uuid','--format=csv,noheader'],text=True).splitlines()
        usable={int(i) for i,u,mem,util in (line.split(', ') for line in cards.splitlines()) if u not in busy and int(mem)>=required.get(int(i),999999) and int(util)<=5}
        if set(required)<=usable:break
        time.sleep(30)
    with ExitStack() as stack:
        policy=child(stack,[sim_python,'-u',adapter,'--checkpoint',weights,'--port',str(policy_port)],
                     dict(common,CUDA_VISIBLE_DEVICES=gpu),cosmos,'policy.log')
        ready(policy,policy_port)
        qwen=None
        if not control:
            qenv=dict(common,CUDA_VISIBLE_DEVICES=str(1-int(gpu)),VLLM_CACHE_ROOT=str(setup/'vllm-cache'),TORCHINDUCTOR_CACHE_DIR=str(setup/'torch-cache'))
            qenv.pop('PYTHONPATH',None)
            qwen_cleanup=stack.enter_context(ExitStack())
            qwen=child(qwen_cleanup,[qwen_python,'-m','vllm.entrypoints.openai.api_server','--host','127.0.0.1',
                       '--port',str(qwen_port),'--model',resources/'models/Qwen3.8-27B-FP8','--served-model-name','qwen38',
                       '--max-model-len','131072','--max-num-seqs','64','--limit-mm-per-prompt','{"image":60,"video":2}',
                       '--gpu-memory-utilization','0.92','--seed','0'],qenv,run,'pair-qwen.log')
            ready(qwen,qwen_port)
        queue=spotter/f'recovery_explore/runs_{run_id}/episodes_cosmos.txt'
        queue.parent.mkdir(exist_ok=True)
        queue.write_text(specs)
        event('waiting for kitchen mounts')
        while not all((setup/'robocasa/robocasa/models/assets'/name).is_symlink() for name in ('textures','fixtures','objects/objaverse','generative_textures')):time.sleep(5)
        index=0
        sim=start_sim(stack,index)
        # The official managed driver sends quit before each arm. Wait until the first service responds.
        deadline=time.monotonic()+240
        while sim.poll() is None and time.monotonic()<deadline:
            try:
                with socket.create_connection(('127.0.0.1',sim_port),2):break
            except OSError:time.sleep(2)
        else:raise RuntimeError('simulation RPC failed to start')
        env=dict(common,ROBOCASA_BIN=str(sim_python.parent),RUN=run_id,TARGET='5',NGPU='2',ON_POD='1',
                 SIM_MANAGED='1',SIM_HOST='127.0.0.1',FAMILY_OVERRIDE='cosmos',POLICY_URL=f'http://127.0.0.1:{policy_port}',
                 ENGINE='qwen',MODEL='qwen38',SCREEN='1',QWEN_PORTS=str(qwen_port),SCREENER_HOST='127.0.0.1',
                 QWEN_KEEP_TURNS='20',STEP_BUDGET_SCALE='1.8',WINDOW='2',TEL_CHUNKS='40',COMPACT_AT='110000',
                 MAX_INTERVENTIONS='8',ALLOW_RESET='0',MAX_RESETS='0',FEWSHOT='0',LEARN='0',CTRL_ONLY=str(int(control)),REUSE_CONTROL='' if control else str(spotter/'recovery_explore/runs_spotter_20261128_02_control_cosmos/results.jsonl'),
                 SKIP_CONTROL='0',ASYNC_SCREEN='2',ASYNC_K='2',JUDGE_DEADLINE='1200',ACT_DEADLINE='2400')
        driver=child(stack,['bash','recovery_explore/judge_driver_v7.sh',str(lane)],env,spotter,'pair-driver.log')
        while driver.poll() is None:
            if sim.poll() is not None:
                if sim.returncode!=0 or index>=24:raise RuntimeError(f'sim exit {sim.returncode} generation {index}')
                time.sleep(3)
                index+=1;sim=start_sim(stack,index)
            if policy.poll() is not None or (qwen and qwen.poll() is not None):raise RuntimeError('inference service exited')
            time.sleep(2)
        if driver.returncode:raise RuntimeError(f'driver exit {driver.returncode}')
        result=spotter/f'recovery_explore/runs_{run_id}_cosmos/results.jsonl'
        rows=[json.loads(line) for line in result.read_text().splitlines()]
        ids={f"{r['task']}:{r['seed']}:{r['episode']}" for r in rows if type(r.get('control_success')) is bool and (control or type(r.get('treatment_success')) is bool)}
        if ids!=set(specs.splitlines()):raise RuntimeError(f'incomplete cases {ids}')
        event('scored all five')
        if qwen is not None:
            ready(qwen, qwen_port)
            qwen_cleanup.pop_all()
            event(f'retained qwen38 pid={qwen.pid} port={qwen_port}')
        
if __name__=='__main__':
    execute()
