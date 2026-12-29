"""Resume the two large MIA files via concurrent verified byte ranges on the same mirror."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os, subprocess, hashlib, time, json
root=Path(os.environ["VLN_RESOURCE_ROOT"])
cache=root/'cache/opennav-judges'
meta=json.loads((cache/'Route2Step.json').read_bytes())
parts=[]
def grab(job):
    name, offset, end, size, dst = job
    for i in range(24):
        have=dst.stat().st_size if dst.exists() else 0
        pos=offset+have
        if pos==end:return
        assert pos<end
        url='https://hf-mirror.com/XiangyunHuang/Route2Step/resolve/'+meta['sha']+'/'+name
        req=['curl','-q','--noproxy','*','-fsSL','--connect-timeout','12','--max-time','145',
             '--speed-limit','24576','--speed-time','20','--range',f'{pos}-{end-1}',
             '--max-filesize',str(end-pos),'-w','%{http_code}', '-o','-',url]
        x=subprocess.run(req,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        chunk=x.stdout[:-3]
        if x.stdout[-3:]==b'206' and 0<len(chunk)<=end-pos:
            if dst.exists() and dst.stat().st_size==end-offset:return
            with dst.open('ab') as stream:
                assert stream.tell()==have
                stream.write(chunk)
            print(time.strftime('%T'),name,pos,pos+len(chunk),flush=True)
            if pos+len(chunk)==end:return
        else:time.sleep(min(i+1,8))
    raise RuntimeError((name,offset,end))
for r in meta["siblings"]:
    name=r['rfilename']
    if not name.startswith('MIA/') or not name.endswith('.safetensors'):continue
    dst=root/'models/Route2Step'/name
    if dst.exists():continue
    f=cache/('Route2Step-'+name.replace('/','_')+'.part')
    n=f.stat().st_size if f.exists() else 0
    jobs=[]
    for k in range(n,r['size'],32<<20):
        jobs.append((name,k,min(k+(32<<20),r['size']),r['size'],cache/(f.name+'.'+str(k))))
    parts.append((f,dst,r['size'],r['lfs']['sha256'],jobs))
with ThreadPoolExecutor(12) as pool:
    futures={job:pool.submit(grab,job) for *_,jobs in parts for job in jobs}
    for f,dst,size,digest,jobs in parts:
        sha=hashlib.sha256()
        if f.exists():
            with f.open('rb') as src:
                for chunk in iter(lambda:src.read(4194304),b''):sha.update(chunk)
        with f.open('ab') as stream:
            for job in jobs:
                futures[job].result()
                assert stream.tell()==job[1]
                data=job[-1].read_bytes()
                sha.update(data)
                stream.write(data)
                stream.flush()
                job[-1].unlink()
        assert sha.hexdigest()==digest and f.stat().st_size==size
        os.link(f,dst)
        f.unlink()
        print('verified',dst,flush=True)
