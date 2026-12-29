"""Single-GPU multimodal worker using a private llama.cpp Unix socket."""
import json
import os
import signal
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from pathlib import Path

from llama_backend import serve, infer
from settings import Case, jobs, load, save, utc, verify

def generate(path, case, session):
    kind = case.pending['kind']
    messages, schema = case.request()
    try:
        rec=infer(path,kind,messages,schema)
        return rec['answer'],dict(session=session.name,timestamp=utc(),prompt_tokens=rec['prompt_tokens'],
                     tokens=rec['tokens'],finish=rec['finish'],request_seconds=round(rec['engine_s'],3))
    except Exception:
        save(case.folder/f'error-{time.time_ns()}.json',dict(input=case.pending,
             session=session.name,traceback=traceback.format_exc()))
        raise

def execute(path, tasks, session, slots):
    queue = iter(jobs(tasks))
    pending = {}
    stats = dict(calls=0,completed=0,errors=0)
    def publish(phase):
        work = [c.arm+'/'+c.folder.name for c in pending.values()]
        rec = dict(utc=utc(),pid=os.getpid(),phase=phase,active=work,**stats)
        save(session/'worker.json',rec)
        print(json.dumps(rec),flush=True)

    with ThreadPoolExecutor(max_workers=slots) as pool:
        def submit(case):
            pending[pool.submit(generate,path,case,session)] = case
        def advance(case):
            # Keep all memory updates and temporary checkpoint patches on this thread.
            if case.advance():
                stats['completed'] += 1
            else:
                submit(case)
        publish('ready')
        while True:
            while len(pending) < slots:
                item = next(queue, None)
                if item is None:
                    break
                case = Case(*item)
                if case.claim():
                    advance(case)
            if not pending:
                break
            publish('generating')
            ready, _ = wait(pending,return_when=FIRST_COMPLETED)
            for future in ready:
                case = pending.pop(future)
                try:
                    answer, meta = future.result()
                except Exception:
                    stats['errors'] += 1
                    case.failed += 1
                    publish('retry')
                    if case.failed>1:
                        raise
                    submit(case)
                    continue
                case.commit(answer,meta)
                stats['calls'] += 1
                advance(case)
        publish('finished')

def main():
    session = Path(sys.argv[1])
    config = load(session/'launch.json')
    assert len(config['cards'])==1 and os.environ['CUDA_VISIBLE_DEVICES']==config['uuid']
    tasks = verify()
    slots = config['slots']
    def interrupt(sig,frame):
        raise SystemExit(128+sig)
    signal.signal(signal.SIGTERM,interrupt)
    with serve(session,slots) as path:
        execute(path,tasks,session,slots)

if __name__=='__main__':
    main()
