import time,os,sys,signal,json
from pathlib import Path
here=Path(__file__).resolve().parent
r=here.parent.parent/'run_20261230_v3b_500_01'
def read(p):return json.loads(p.read_bytes())
def log(*a):print(time.strftime('%FT%TZ',time.gmtime()),*a,flush=True)
waiting={'9801':(1605479,1604878),'7201':(1606091,1605459)}
stopped={}
def check(i,p,parent):
 f=Path('/proc',str(p))
 if not f.exists():return False
 cmd=(f/'cmdline').read_bytes().decode().split('\0')
 return (int((f/'stat').read_text().split()[3])==parent and '--lane' in cmd and '--group' in cmd and 'stream_rxr150' in cmd and any(x.endswith('/api_branch_v001/run_20261230_v3b_500_01/runner.py') for x in cmd) and int(Path('/proc',str(parent),'stat').read_text().split()[3])==1578823)
try:
 while not (here/'release').exists() and not (r/'halt.json').exists() and not (here.parent/'halt.json').exists() and Path('/proc/1578823').exists():
  for i,(p,parent) in list(waiting.items()):
   d=r/'stream_rxr150/episodes'/i
   if not Path('/proc',str(p)).exists():
    del waiting[i];log('already exited',i);continue
   if not (d/'scored.json').exists():continue
   rec=read(d/'scored.json'); start=read(d/rec['attempt']/'start.json')
   if start['pid']==p and check(i,p,parent) and rec['result']['episode_id']==i and rec['lane']==start['lane']:
    if rec['lane'] in read(r/'concurrency.json')['leases'].values():continue
    stopped[i]=(p,parent)
    os.kill(p,signal.SIGSTOP)
    log('holding only scored simulator during teardown',i,p)
   del waiting[i]
  if not waiting and not stopped:break
  if not waiting and (here/'leased').is_file():break
  time.sleep(.03 if waiting else .25)
finally:
 for i,(p,parent) in stopped.items():
  if check(i,p,parent):
   os.kill(p,signal.SIGCONT);log('released simulator',i,p)
