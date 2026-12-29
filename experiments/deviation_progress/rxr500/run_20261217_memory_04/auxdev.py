"""Run named OpenNav development batches on the secondary service only."""
import json,fcntl,subprocess,sys
from cohort_night import OUT

if sys.argv[1]=='run':
    import batch
    for tag in sys.argv[2:]:
        assert tag.rsplit('_',1)[-1] in ('dev','screen','larger')
        with (OUT/'pilot.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            batch.main(tag,'pilot')
else:
    label=sys.argv[1]
    with (OUT/(label+'.log')).open('x') as f:
        p=subprocess.Popen([sys.executable,'-Bu','auxdev.py','run',*sys.argv[2:]],stdout=f,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)
    (OUT/(label+'.pid')).write_text(str(p.pid))
    print(label,p.pid)
