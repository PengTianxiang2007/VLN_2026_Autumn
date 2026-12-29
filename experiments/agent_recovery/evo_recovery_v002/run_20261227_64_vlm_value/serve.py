"""Local supervisor, bound to loopback, scoped to one run and stopped on release or failure."""
import os
from pathlib import Path
import signal
import sys
import time
from urllib.parse import urlsplit

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(ROOT))
from core.evo_recovery.service import local_server, terminate
from scripts.evo_workers import utc,save

if __name__=='__main__':
    card=int(sys.argv[1])
    assert card==1
    created=time.monotonic()
    out=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')/sys.argv[2]
    out.mkdir(parents=True,exist_ok=False)
    signal.signal(signal.SIGTERM,terminate)
    about=dict(start=utc(),pid=os.getpid(),gpu=card,sequences=4,kv_bytes=3*1024**3)
    save(out/'status.json',dict(about,phase='loading'))
    try:
        with local_server(card,'route53-qwen27b',out,max_seqs=about['sequences'],
                          kv_bytes=about['kv_bytes'],startup_timeout=10800,eager_read=True) as url:
            about.update(port=urlsplit(url).port,ready=utc())
            save(out/'status.json',dict(about,phase='ready'))
            while not (out/'release').exists():
                if time.monotonic()-created > 18000: raise TimeoutError("5 hour service bound")
                time.sleep(4)
    except BaseException as exc:
        save(out/'status.json',dict(about,phase='interrupted',error=str(exc),end=utc()))
        raise
    else:
        save(out/'status.json',dict(about,phase='released',end=utc()))
