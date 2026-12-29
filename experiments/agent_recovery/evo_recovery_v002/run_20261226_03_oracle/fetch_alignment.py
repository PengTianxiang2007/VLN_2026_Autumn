"""Fetch only the published FG-R2R validation alignment. Verify exact Git blob and keep preexisting files."""
from pathlib import Path
import os
import json
import hashlib
import subprocess
import time
import base64
import tempfile

REV='305ed4cd219d79306bc38650899edc14cfdcfb69'
BLOB='9f3828ae66af8b897d1d0f31522e205db9500caa'
FILE='FGR2R_val_unseen.json'
REPO='YicongHong/Fine-Grained-R2R'
SOURCES=[f'https://raw.githubusercontent.com/{REPO}/{REV}/data/{FILE}',
         f'https://raw.githubusercontent.com/{REPO}/master/data/{FILE}',
         f'https://api.github.com/repos/{REPO}/git/blobs/{BLOB}']

def valid(blob):
    return len(blob)==2052727 and hashlib.sha1(b'blob 2052727\0'+blob).hexdigest()==BLOB

if __name__=='__main__':
    root=Path(os.environ['VLN_RESOURCE_ROOT'])
    dst=root/'assets/FG-R2R'/FILE
    dst.parent.mkdir(exist_ok=True,parents=True)
    cache=root/'cache/fg-r2r'
    cache.mkdir(exist_ok=True,parents=True)
    if dst.exists():
        assert valid(dst.read_bytes()),'Keep existing file, verify manually'
    else:
        for attempt in range(8):
            url=SOURCES[attempt//2%len(SOURCES)]
            path=cache/f'{FILE}.{time.time_ns()}.download'
            opt=[] if attempt%2==0 else ['--noproxy','*','-4']
            print(url,'proxy' if not opt else 'direct',flush=True)
            ret=subprocess.run(['curl','-LfSs','--connect-timeout','15','--max-time','165',*opt,url,'-o',str(path)])
            if ret.returncode: continue
            b=path.read_bytes()
            if 'api.github.com' in url: b=base64.b64decode(json.loads(b)['content'])
            if not valid(b): continue
            with dst.open('xb') as f: f.write(b)
            break
    b=dst.read_bytes()
    assert valid(b)
    print(dst,len(json.loads(b)),hashlib.sha256(b).hexdigest(),flush=True)
