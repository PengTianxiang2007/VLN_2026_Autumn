"""Select an idle physical GPU, lock it and run the recorded RxR batch."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import fcntl, json, os, signal, subprocess, sys, time

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
OUT = PROJECT/'outputs'/HERE.relative_to(PROJECT/'experiments')
def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
def state(phase, **data):
    p=OUT/'queue.json'
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(dict(phase=phase, pid=os.getpid(), at=stamp(), **data), indent=2)+'\n')
    tmp.replace(p)
def candidates(shared_gpu):
    def query(flag, fields):
        return subprocess.check_output(['nvidia-smi',f'--query-{flag}={fields}','--format=csv,noheader,nounits'],text=True,timeout=25)
    if shared_gpu is not None:
        for line in query('gpu', 'index,uuid').splitlines():
            idx, uuid = line.split(',')
            if int(idx) == shared_gpu:
                return [(shared_gpu, uuid.strip())]
        raise ValueError(f'Physical GPU {shared_gpu} is unavailable')
    used={l.strip() for l in query('compute-apps','gpu_uuid').splitlines()}
    cards=query('gpu','index,uuid,memory.total,memory.used,utilization.gpu')
    ids=[]
    for line in cards.splitlines():
        idx,uuid,total,memory,util=[s.strip() for s in line.split(',')]
        if uuid not in used and int(total)>=24576 and int(memory)<=768 and int(util)<=5:
            ids.append((int(idx),uuid))
    return ids
@contextmanager
def claim(idx):
    with open(f'/tmp/vln_2026_gpu_{idx}.lock','a') as f:
        try: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        yield True
def run(shared_gpu):
    with open(OUT/'queue.lock','a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        while True:
            if not (OUT/'ready.json').is_file():
                state('preparing_environment')
            else:
                try: cards=candidates(shared_gpu)
                except (OSError,ValueError,subprocess.SubprocessError) as exc:
                    state('waiting_for_gpu',reason=str(exc));time.sleep(30);continue
                state('waiting_for_gpu')
                for idx,uuid in cards:
                    with claim(idx) as acquired:
                        if not acquired or (idx,uuid) not in candidates(shared_gpu):continue
                        proc=subprocess.Popen([sys.executable,str(HERE/'batch.py'),str(idx),uuid],start_new_session=True)
                        state('running',gpu=idx,gpu_uuid=uuid,batch_pid=proc.pid,shared=shared_gpu is not None)
                        try: rc=proc.wait()
                        finally:
                            if proc.poll() is None:
                                os.killpg(proc.pid,signal.SIGTERM)
                                try: proc.wait(timeout=30)
                                except subprocess.TimeoutExpired:
                                    os.killpg(proc.pid,signal.SIGKILL);proc.wait()
                        state('completed' if rc==0 else 'failed',gpu=idx,exit_code=rc)
                        return rc
            time.sleep(30)
if __name__=='__main__':
    signal.signal(signal.SIGTERM,lambda *_:sys.exit(143))
    parser = argparse.ArgumentParser()
    parser.add_argument('--share-gpu', type=int, metavar='INDEX', help='Run on this physical GPU alongside its existing workloads.')
    raise SystemExit(run(parser.parse_args().share_gpu))
