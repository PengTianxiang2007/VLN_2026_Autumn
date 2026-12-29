"""Build web media from the exact recorded front views, including in-place turns."""
from candidates import *
import subprocess
from concurrent.futures import ThreadPoolExecutor
raw,scores=sources()
keys=(HERE/'cases.txt').read_text().split()
jobs=[]
for k in keys:
    c,s,f,e,p,m,q=record(k,raw,scores)
    assert len(p)==int(s['actions'])+2 and p[-1]['action_id']==0
    out=DEST/'online'/'frames'/k
    out.mkdir(exist_ok=True,parents=True)
    for row in p[:-1]:
        dest=out/(str(row['step'])+'.webp')
        src=f/row['rgb']
        if not dest.exists(): jobs.append(f"{src}\t{dest}\n")
def run(lines):
    return subprocess.check_output([str(DEST/'encode')],input=''.join(lines),text=True)
print(len(jobs),'pending')
with ThreadPoolExecutor(3) as pool:
    stats=''.join(pool.map(run,[jobs[i::3] for i in range(3)])).splitlines()
print(Counter(x.rsplit(' ',1)[0] for x in stats),sum(int(x.split()[-1]) for x in stats))

