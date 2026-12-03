"""Single in-flight request across both providers and all cases."""
import os
import sys
import subprocess
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts import run_rxr_api_latency3 as bench
from scripts import run_rxr_gpu_reallocation as gpu
from core.codex_client import now,save

REL=Path('deviation_progress/rxr30_v006/run_20261128_latency_serial_01')
OUT=ROOT/'outputs'/REL
def run(provider):
    bench.OUT=OUT/provider
    started=time.monotonic()
    for eid in bench.IDS:
        (bench.OUT/eid).mkdir(parents=True)
        save(OUT/'status.json',dict(provider=provider,case=eid,phase='running',utc=now()))
        bench.worker(eid)
    save(bench.OUT/'summary.json',dict(seconds=time.monotonic()-started,cases={eid:bench.read(bench.OUT/eid/'timing.json') for eid in bench.IDS}))

if __name__=='__main__':
    for k in list(os.environ):
        if k.lower() in ('https_proxy','http_proxy','all_proxy'):os.environ.pop(k)
    os.environ.update(NO_PROXY='*',no_proxy='*')
    if sys.argv[1]=='qwen':
        run('qwen')
    else:
        import json,signal,select
        prior=gpu.OUT
        # End the superseded benchmark clients only. Their original supervisor releases vLLM.
        for eid,pid in bench.read(prior/'workers.json').items():
            path=Path('/proc',str(pid),'cmdline')
            try:
                fd=os.pidfd_open(pid)
                argv=path.read_bytes().split(b'\0')
                if argv[-3:-1]==[str(ROOT/'scripts/run_rxr_api_latency3.py').encode(),eid.encode()]:
                    signal.pidfd_send_signal(fd,signal.SIGTERM)
                os.close(fd)
            except (ProcessLookupError,FileNotFoundError):pass
        run('deepseek')
        # The independent client queue submits Qwen requests to the retained GPU1 service.
