"""Verify local_server cleanup after the last expert exits, using this run's process handles."""
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import time

out = Path(sys.argv[1])
parent, server, engine = map(int, sys.argv[2:])
cards = json.loads((out/'launch.json').read_text())['workers']
experts = [json.loads((out/f'gpu{g}.json').read_text())['pid'] for g in cards]
pids = experts + [server,engine]
handles = {pid: os.pidfd_open(pid) for pid in pids}
for pid in pids:
    proc = Path('/proc')/str(pid)
    assert int((proc/'stat').read_text().rsplit(')',1)[1].split()[1]) == (server if pid==engine else parent)
    if pid in experts:
        assert b'run_20261219_stream_t2_codebot_sol_high_01' in (proc/'cmdline').read_bytes()
assert b'vllm.entrypoints.openai.api_server' in Path(f'/proc/{server}/cmdline').read_bytes()
assert os.getpgid(engine) == server
print('Watching',pids,flush=True)
for pid in experts:
    select.select([handles[pid]],[],[])
# No remaining consumers. Give the launcher time to close its own server first.
fallback = []
for pid in (server,engine):
    fd = handles[pid]
    for timeout, sig in ((90,signal.SIGTERM),(30,signal.SIGKILL)):
        if select.select([fd],[],[],timeout)[0]:
            break
        try:
            signal.pidfd_send_signal(fd, sig)
            fallback.append([pid,sig.name])
        except ProcessLookupError:
            break
    select.select([fd],[],[])
for _ in range(20):
    output = subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True)
    remaining = sorted(set(pids) & {int(i) for i in output.split() if i.isdigit()})
    if not remaining:
        break
    time.sleep(1)
report = dict(utc=time.strftime('%FT%TZ',time.gmtime()),pids=pids,released=not remaining,remaining=remaining,fallback=fallback)
(out/'release.json').write_text(json.dumps(report,indent=2)+'\n')
print(report)
