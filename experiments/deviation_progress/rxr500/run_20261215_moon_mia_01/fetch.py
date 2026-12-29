"""Download missing frozen RxR volumes from ModelScope. Preserve existing archives."""
import os, hashlib, time, json, concurrent.futures
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
INDEX=ROOT/'experiments/reproduction/streamvln_rxr/online500_20261201'
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
ASSETS=Path(os.environ['VLN_RESOURCE_ROOT'])/'assets/RxR-CE-Online500-20261201'
CHECKS={name:sha for sha,name in (x.split() for x in (INDEX/'SHA256SUMS').read_text().splitlines())}
URL='https://www.modelscope.cn/api/v1/datasets/TianxiangPeng/RxR-CE-Online500-20261201/repo'
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as fd:
        for chunk in iter(lambda:fd.read(4<<20),b''):h.update(chunk)
    return h.hexdigest()

def verify(f):
    if digest(f)!=CHECKS[f.name]:raise ValueError('Existing file SHA256 mismatch: '+f.name)
    return f.stat().st_size

def get(name):
    import requests
    f=ASSETS/name
    if f.exists():
        size=verify(f)
        source='local'
    else:
        source='ModelScope'
        tmp=f.with_suffix('.tar.partial')
        headers={'Authorization':'Bearer '+os.environ['MODELSCOPE_API_TOKEN'],'Accept-Encoding':'identity'}
        with requests.Session() as session:
            session.trust_env=False
            for i in range(14):
                try:
                    n=tmp.stat().st_size if tmp.exists() else 0
                    if n and i==0 and digest(tmp)==CHECKS[name]:break
                    with session.get(URL,params={'Revision':'master','FilePath':name},
                                     headers=dict(headers,Range=f'bytes={n}-'),stream=True,timeout=(15,65)) as response:
                        if response.status_code==206:
                            cr=response.headers['Content-Range']
                            assert cr.startswith('bytes '+str(n)+'-'),cr
                            total=int(cr.split('/')[-1])
                        elif response.status_code==200 and n==0:
                            total=int(response.headers['Content-Length'])
                        else:raise IOError('http '+str(response.status_code))
                        h=hashlib.sha256()
                        if n:
                            with tmp.open('rb') as src:
                                for b in iter(lambda:src.read(4<<20),b''):h.update(b)
                        with tmp.open('ab') as fd:
                            assert fd.tell()==n
                            for chunk in response.iter_content(1<<20):
                                fd.write(chunk)
                                h.update(chunk)
                    if tmp.stat().st_size!=total:raise IOError('incomplete')
                    if h.hexdigest()!=CHECKS[name]:
                        tmp.rename(tmp.with_suffix('.invalid-'+str(time.time_ns())))
                        raise ValueError('bad digest')
                    break
                except (requests.RequestException,OSError,ValueError) as error:
                    print(time.strftime('%T'),name,'retry',i,type(error).__name__,flush=True)
                    time.sleep(min(15,2+i))
            else:raise RuntimeError(name)
        os.link(tmp,f)
        tmp.unlink()
        size=f.stat().st_size
    print(time.strftime('%T'),source,name,size,'verified',flush=True)
    return {'name':name,'size':size,'source':source,'sha256':CHECKS[name]}
if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    ASSETS.mkdir(parents=True,exist_ok=True)
    volumes=[n for n in CHECKS if n.endswith('.tar')]
    assert len(volumes)==41
    for name in CHECKS:
        if name not in volumes:verify(INDEX/name)
    print(time.strftime('%T'),'verified 3 manifests',flush=True)
    with concurrent.futures.ThreadPoolExecutor(10) as pool:
        done=list(pool.map(get,sorted(volumes,key=lambda n:(ASSETS/n).exists())))
    (OUT/'verified.json').write_text(json.dumps(done,indent=2))
    print(time.strftime('%T'),'complete',len(done),sum(r['size'] for r in done))
