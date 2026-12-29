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
parent, server = map(int, sys.argv[2:4])
server_proc = Path('/proc') / str(server)
assert (server_proc/'stat').read_text().rsplit(')',1)[1].split()[1] == str(parent)
assert b'vllm.entrypoints.openai.api_server' in (server_proc/'cmdline').read_bytes()
if len(sys.argv) == 5:
    engine = int(sys.argv[4])
else:
    # Bind only this supervisor's own engine, which appears during startup.
    print('Attaching to supervisor', server, flush=True)
    server_fd = os.pidfd_open(server)
    deadline = time.monotonic()+1200
    while time.monotonic() < deadline:
        if select.select([server_fd],[],[],2)[0]:
            raise SystemExit('Supervisor already exited')
        children = (server_proc/'task'/str(server)/'children').read_text().split()
        engines = [int(pid) for pid in children if (Path('/proc')/pid/'comm').read_text().startswith('VLLM::Engine')]
        if len(engines)==1:
            engine = engines[0]
            break
    else:
        raise SystemExit('Supervisor startup timeout')
cards = json.loads((out/'launch.json').read_text())['workers']
experts = [json.loads((out/f'gpu{g}.json').read_text())['pid'] for g in cards]
pids = experts + [server,engine]
handles = {pid: os.pidfd_open(pid) for pid in pids}
for pid in pids:
    proc = Path('/proc')/str(pid)
    assert int((proc/'stat').read_text().rsplit(')',1)[1].split()[1]) == (server if pid==engine else parent)
    if pid in experts:
        assert b'run_20261219_stream_t2_codebot_sol_high_02b' in (proc/'cmdline').read_bytes()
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
