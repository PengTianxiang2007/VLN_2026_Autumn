"""Fetch inference files only. Verify against publisher metadata before publishing."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import json, hashlib, os, time, subprocess, urllib.request, sys

root = Path(os.environ['VLN_RESOURCE_ROOT'])
cache = root/'cache'/'opennav-judges'
cache.mkdir(exist_ok=True,parents=True)
def metadata(key, url):
    p=cache/(key+'.json')
    if not p.exists():
        for n in range(6):
            src=url.replace("huggingface.co","hf-mirror.com") if n%2==0 else url
            try:
                cmd=['curl','-q','-fsSL','--max-time','18',src]
                if n%2==0:cmd[2:2]=['--noproxy','*']
                content=subprocess.check_output(cmd)
                if key=='Route2Step' and not any(e.get('lfs') for e in json.loads(content)['siblings']):continue
                break
            except (ValueError,subprocess.CalledProcessError):time.sleep(1)
        else:raise RuntimeError("metadata unavailable")
        json.loads(content)
        p.write_bytes(content)
    return json.loads(p.read_bytes())

def fetch(model):
    if model=='MOON':
        d=metadata(model,'https://www.modelscope.cn/api/v1/models/jmzhou/moon-iclr2027-weights/repo/files?Revision=master&Recursive=true')
        prefixes=['base_policy/navida_qwen3vl_stage2_v2/','judge_checkpoint-1500/']
        files=[(e['Path'],e['Size'],e['Sha256']) for e in d['Data']['Files'] if e['Type']=='blob' and e['Path'].startswith(tuple(prefixes)) and e['Name'].endswith(('.json','.jinja','.txt','.safetensors')) and e['Name']!='trainer_state.json']
        urls=['https://www.modelscope.cn/models/jmzhou/moon-iclr2027-weights/resolve/master/']
    else:
        d=metadata(model,'https://huggingface.co/api/models/XiangyunHuang/Route2Step?blobs=true')
        files=[(e['rfilename'],e['size'],e.get('lfs',{}).get('sha256') or e['blobId']) for e in d['siblings'] if e['rfilename'].startswith('MIA/')]
        urls=['https://'+site+'/XiangyunHuang/Route2Step/resolve/'+d['sha']+'/' for site in ('hf-mirror.com','huggingface.co')]
    base=root/'models'/model
    def download(file):
        name,size,digest=file
        path=base/name
        path.parent.mkdir(exist_ok=True,parents=True)
        part=cache/(model+'-'+name.replace('/','_')+'.part')
        def verify(p):
            if p.stat().st_size!=size:return False
            h=hashlib.sha256() if len(digest)==64 else hashlib.sha1(f'blob {size}\0'.encode())
            with p.open('rb') as f:
                for b in iter(lambda:f.read(4194304),b''):h.update(b)
            return h.hexdigest()==digest
        if path.exists():
            if not verify(path):raise ValueError('Existing file differs: '+name)
            return
        for i in range(7):
            url=urls[i%len(urls)]+name
            if not part.exists() or part.stat().st_size!=size:
                cmd=['curl','-q','-fsSL','--connect-timeout','12','--speed-limit','20480','--speed-time','30','--max-time','1600' if size>50000000 else '45','--continue-at','-','-o',str(part),url]
                if i%len(urls)==0:cmd[2:2]=['--noproxy','*']
                if subprocess.run(cmd).returncode:
                    time.sleep(1+i)
                    continue
            if verify(part):
                os.link(part,path)
                part.unlink()
                print(time.strftime('%T'),name,size,'verified',flush=True)
                return
            if part.exists() and part.stat().st_size>=size:part.rename(part.with_suffix('.bad-'+str(time.time_ns())))
        raise IOError(name)
    with ThreadPoolExecutor(max_workers=5) as pool:
        tasks=[pool.submit(download,f) for f in sorted(files,key=lambda f:-f[1])]
        for task in as_completed(tasks):task.result()
    print('Complete',model,flush=True)

if __name__=='__main__':fetch(sys.argv[1])
