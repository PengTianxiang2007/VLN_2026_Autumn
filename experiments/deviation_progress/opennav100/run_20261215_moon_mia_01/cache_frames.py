"""Optional private local read cache for both workers. Pack only original PNG bytes."""
import os
import json
import zipfile
import sys
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from prepare import OUT,ROOT

def pack(c):
    src=ROOT/c['capture']
    out=cache/(c['key']+'.zip')
    if out.exists():return
    with zipfile.ZipFile(out.with_suffix('.tmp'), 'w', compression=zipfile.ZIP_STORED) as arc:
        for i in range(c['steps']+1):
            name=f'{i:04d}.png'
            data=(src/name).read_bytes()
            if not data.startswith(b'\x89PNG'):raise ValueError(src/name)
            arc.writestr(name,data)
    out.with_suffix('.tmp').rename(out)
    print(time.strftime('%T'),out.name,out.stat().st_size,flush=True)

if __name__=='__main__':
    cache=Path(sys.argv[1])
    cache.mkdir(exist_ok=True)
    rows=json.loads((OUT/'cases.json').read_bytes())
    with ThreadPoolExecutor(max_workers=10) as pool:
        list(pool.map(pack, sorted(rows,key=lambda c:c['steps'])))
