"""Run one offline verdict with the released Spotter Codex dispatch and parser."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import time

project = Path(__file__).resolve().parents[4]
base = project / 'outputs/spotter'
repo = base / 'run_20261128_01/Spotter'
driver = (repo/'recovery_explore/judge_driver_v7.sh').read_text()
case = repo / 'recovery_explore/runs_spotter_20261128_03_pair2_cosmos/lane40013/jd-PnPCabToCounter_s195_ep0'
prompt = case/'p_w5.txt'
image = case/'w5/wam_montage.png'
assert str(image) in prompt.read_text()
out = base/'run_20261129_codex_window_01'
out.mkdir(exist_ok=False)
cwd = out/'window'
cwd.mkdir()
branch = driver.split('    elif [ "$ENGINE" = "codex" ]; then\n',1)[1].split('\n    else\n      local args=(-p',1)[0]
branch = branch.replace('--dangerously-bypass-approvals-and-sandbox -s danger-full-access','-s read-only')
parser = 'extract_json(){'+driver.split('extract_json(){',1)[1].split('\njfield(){',1)[0]
# Keep the actual Codex command and its event merger. Measure the child directly
# so the original driver's two-second watchdog polling is excluded.
probe = out/'measure.py'
probe.write_text("""import json,subprocess,sys,time
from pathlib import Path
t=time.monotonic()
with open(sys.argv[2],'wb') as log:
    p=subprocess.run(sys.argv[3:],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,timeout=int(sys.argv[1]))
Path(sys.argv[2]+'.clock.json').write_text(json.dumps({'cli_seconds':time.monotonic()-t,'rc':p.returncode}))
sys.exit(p.returncode)
""")
shell = 'run_with_deadline(){ python3 "$PROBE" "$@"; }\njudge(){\n'+branch+'\n}\n'+parser+'\njudge "$@"\nextract_json "$2" > "$PARSED"\n'
script = out/'dispatch.sh'
script.write_text(shell)
binary = Path('/mnt/nas/gezuhao/PengTianxiang/codex-bin/codex')
env = dict(os.environ, CODEX_HOME='/mnt/nas/gezuhao/PengTianxiang/.codex',
           PATH=str(binary.parent)+':'+os.environ['PATH'], SID='', MODEL='gpt-6.1-sol', REASONING='xhigh',
           CD=str(cwd), P=str(repo), PROBE=str(probe), PARSED=str(out/'verdict.json'),
           RD_CAM_EST='0',NO_PROXY='localhost,127.0.0.1',no_proxy='localhost,127.0.0.1')
for key in ('http_proxy','https_proxy','all_proxy','HTTP_PROXY','HTTPS_PROXY','ALL_PROXY'):
    env[key]='http://127.0.0.1:7892'
record = dict(task='PnPCabToCounter',seed=195,episode=0,window=5,model=env['MODEL'],effort=env['REASONING'],
              prompt_bytes=prompt.stat().st_size,image_wh=struct.unpack('>II',image.read_bytes()[16:24]),
              prompt_sha256=hashlib.sha256(prompt.read_bytes()).hexdigest(),image_sha256=hashlib.sha256(image.read_bytes()).hexdigest())
(out/'input.json').write_text(json.dumps(record,indent=2))
subprocess.run(['bash',script,prompt,out/'judge.json','2700',image],cwd=cwd,env=env,check=True)
clock=json.loads((out/'judge.jsonl.clock.json').read_text())
result=json.loads((out/'judge.json').read_text())
verdict=json.loads((out/'verdict.json').read_text())
summary=dict(**record,**clock,official_duration_ms=result['duration_ms'],usage=result.get('usage'),
             verdict=verdict.get('verdict'),valid=clock['rc']==0 and verdict.get('verdict') in ('ok','intervene','giveup'))
(out/'summary.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary),flush=True)
