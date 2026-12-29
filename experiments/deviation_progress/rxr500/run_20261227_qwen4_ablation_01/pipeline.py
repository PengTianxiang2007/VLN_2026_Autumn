"""No GPU claim or inference until the 14/18-step offline and live runs have finished."""
import fcntl
import os
import sys
import time
import traceback
import context
from context import OUT, INTERVALS, PRIOR, ready, load, save, utc

def run():
    guard=(OUT/'pipeline.lock').open('a')
    fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
    while not ready():
        if (OUT/'pause').exists():raise SystemExit('paused')
        info=load(PRIOR/'status.json')
        save(OUT/'status.json',dict(phase='waiting_for_intervals',pid=os.getpid(),utc=utc(),
             previous_phase=info['phase'],completed={k:0 for k in context.CLOCKS}))
        time.sleep(20)
    if (OUT/'pause').exists():raise SystemExit('paused')
    sys.path.append(str(INTERVALS))
    from tp2_runner import main
    from scoring import score
    main(context,score)
if __name__=='__main__':run()
