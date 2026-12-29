import sys, os, json, fcntl, shutil, socket, subprocess, time, signal, csv, traceback
from pathlib import Path
from contextlib import ExitStack
from concurrent.futures import ThreadPoolExecutor
from queue import Queue, Empty
from tempfile import mkdtemp
from datetime import datetime, timezone
here=Path(__file__).resolve().parent
root=here.parents[3]
out=root/'outputs'/here.relative_to(root/'experiments')
rt=(root/'.runtime/rxr-online').resolve()
baseline=root/'outputs/deviation_progress/opennav100/run_20261211_online_01'
source=root/'outputs/agent_recovery/opennav100/run_20261212_asena_sol_xhigh_rsi6/supervisor0'
sys.path[:0]=[str(rt),str(root)]
import launch, core
sys.path.insert(0,str(rt/'source/runtime'))
core.__path__.insert(0,str(rt/'source/runtime/core'))
from core.rxr_qwen_supervision import QwenSupervision
def now():return datetime.now(timezone.utc).isoformat()
def log(*args):print(' '.join(map(str,[now(),*args])),flush=True)
def save(p,x):
 tmp=p.with_suffix('.tmp')
 tmp.write_text(json.dumps(x,indent=2,ensure_ascii=False))
 tmp.replace(p)
def read(p):return json.loads(p.read_bytes())
rows=[dict(r,seed=100,capture=lane+'/'+r['capture']) for lane in ['lane0','lane1'] for r in map(json.loads,(baseline/lane/'result.json').read_text().splitlines())]
assert sum(r['frames'] for r in rows)==8390

assert len(rows)==len(set(r['episode_id'] for r in rows))==100 and all(r['seed']==100 for r in rows)
def case(r):return out/str(r['episode_id'])
def replay(r,cfg):
 src=baseline/r['capture']
 path=case(r)
 path.mkdir(exist_ok=True)
 attempt=Path(mkdtemp(dir=path,prefix='try_'))
 assert read(src/'episode.json')['instruction'].strip()==r['episode_instruction'].strip()
 save(attempt/'episode.json',dict(instruction=r['episode_instruction']))
 n=r['frames']
 for i in range(n):
  name=f'{i:04}.png'
  (attempt/name).symlink_to(src/name)
 with QwenSupervision(attempt,cfg) as m:
  for i in range(n):
   if i:m.before_action(i-1)
   m.arrived(i)
   m.observed(i,i==n-1)
 result=read(attempt/'qwen_supervision/result.json')
 assert result['terminal']==n-1 and result['verdicts']>0 and result['windows']==(n+5)//6
 alarm=result['first_alarm'] or {}
 save(path/'done.json',dict(episode_id=r['episode_id'],scene=r['scene_id'],seed=r['seed'],success=int(r['success']),spl=r['spl'],frames=n,alarm=int(bool(alarm)),A=alarm.get('A'),B=alarm.get('B'),terminal_only=int(alarm.get('B')==n-1),attempt=attempt.name,config=str(cfg.relative_to(out))))
 log(cfg.parent.name,r['episode_id'],alarm.get('B'))
def serve(device,q):
 gpu,uuid=device
 lane=Path(mkdtemp(dir=out,prefix=f'gpu{gpu}_'))
 config=read(source/'config.json')
 for fn in config['prompts'].values():shutil.copyfile(source/fn,lane/fn)
 with socket.socket() as sock:
  sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
 cmd=launch.service_command(port)
 for flag,v in [('--gpu-memory-utilization','0.67'),('--max-model-len','16384'),('--limit-mm-per-prompt','{"image":8,"video":0}')]:
  cmd[cmd.index(flag)+1]=v
 cmd+=['--kv-cache-memory-bytes','1610612736']
 env=dict(os.environ,CUDA_VISIBLE_DEVICES=gpu,CUDA_DEVICE_ORDER='PCI_BUS_ID',OMP_NUM_THREADS='4')
 config['endpoint']=f'http://127.0.0.1:{port}/v1/chat/completions'
 save(lane/'config.json',config)
 with ExitStack() as stack:
  proc=launch.spawn(stack,['bash','-c','source "$1"; shift; export PATH="$QWEN_VENV/bin:$PATH"; exec "$@"','qwen',str(rt/'qwen.env'),*cmd],env,rt,lane/'qwen.log')
  log('loading',gpu,proc.pid,port)
  save(lane/'service.json',dict(start=now(),gpu=gpu,uuid=uuid,pid=proc.pid,cmd=cmd))
  deadline=time.time()+600
  while not launch.ready(port,config['model']):
   if proc.poll() is not None or time.time()>deadline or ending:raise RuntimeError(str(lane))
   time.sleep(2)
  log('ready',gpu)
  while not ending:
   try:r=q.get_nowait()
   except Empty:break
   try:replay(r,lane/'config.json')
   except Exception:
    traceback.print_exc()
    if len(list(case(r).glob('try_*')))<3:q.put(r)
    if proc.poll() is not None:break
 log('released',gpu)
 (lane/'released.txt').write_text(now())
def finish():
 vals=[read(case(r)/'done.json') for r in rows]
 summary={}
 for name,arr in [('all',vals),('failure',[v for v in vals if not v['success']]),('success',[v for v in vals if v['success']])]:
  summary[name]=dict(count=len(arr),alarms=sum(v['alarm'] for v in arr),terminal_only=sum(v['terminal_only'] for v in arr),frames=sum(v['frames'] for v in arr))
 save(out/'summary.json',summary)
 with (out/'episodes.csv').open('w',encoding='utf-8-sig') as f:
  w=csv.DictWriter(f,fieldnames=list(vals[0])[:-2]);w.writeheader();w.writerows([{k:v[k] for k in w.fieldnames} for v in vals])
 log('completed',summary)
ending=False
def quit_after_case(*_):
 global ending
 ending=True
if __name__=='__main__':
 out.mkdir(exist_ok=True,parents=True)
 signal.signal(signal.SIGTERM,quit_after_case);signal.signal(signal.SIGINT,quit_after_case)
 q=Queue()
 for r in sorted(rows,key=lambda r:-r['frames']):
  if not (case(r)/'done.json').exists():q.put(r)
 if not q.empty():
  with ExitStack() as stack:
   info=subprocess.check_output(['nvidia-smi','--query-gpu=index,uuid,memory.free,utilization.gpu','--format=csv,noheader,nounits'],text=True)
   log(info)
   devices=[]
   for row in sorted(info.splitlines(),key=lambda x:-int(x.split(',')[2])):
    g,u,free,util=map(str.strip,row.split(','))
    if int(free)<35000 or int(util)>60:continue
    lock=stack.enter_context(open(f'/tmp/vln_2026_gpu_{g}.lock','a'))
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:continue
    devices.append((g,u))
    if len(devices)==min(q.qsize(),3):break
   if not devices:raise RuntimeError('No capacity')
   snap=Path(mkdtemp(dir=out,prefix='source_'))
   shutil.copytree(rt/'source/runtime',snap/'runtime')
   for p in [Path(__file__),rt/'launch.py',rt/'codex_chat_template.jinja']:shutil.copy(p,snap)
   save(snap/'input.json',rows)
   with ThreadPoolExecutor(len(devices)) as pool:
    futures=[pool.submit(serve,d,q) for d in devices]
    for f in futures:
     try:f.result()
     except Exception:traceback.print_exc()
 finish()
