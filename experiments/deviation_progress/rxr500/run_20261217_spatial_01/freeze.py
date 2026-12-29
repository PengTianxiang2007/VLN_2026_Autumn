"""Lock the decision panel and source hashes before opening paired scores."""
from dataclasses import asdict
from sources import HERE,CONFIRM,ROOT,DATA,read,sha,now,once,verify
from detector import PANEL,PRIMARY
import json

LOCK=HERE/'frozen.json'


def definition():
    parent=verify()
    files=[HERE/f for f in ('adapter.py','ask.py','ablate.py','replay.py','detector.py','extract.py',
                            'inquiry.py','sources.py','freeze.py')]
    files.extend([CONFIRM/'frozen.json',CONFIRM/'routes.json',CONFIRM.with_name('run_20261216_evo_options_01')/'routes.json',
                  ROOT/'core/evo_recovery/spatial.py'])
    return dict(primary=PRIMARY,policies={v:asdict(p) for v,p in PANEL.items()},
                model=parent['model'],visual='siglip-so400m-patch14-384',temperature=parent['temperature'],
                seed=parent['supervisor_seed'],parent=parent['policies']['v106'],
                files={str(p.relative_to(ROOT)):sha(p) for p in files},
                selection='OpenNav-100 only, both experts. Prior archive weights and v106 unchanged.',
                evaluation='Paired RxR batches D and E. Previously reported for v106. No updating in validation.',
                acceptance='Each batch and expert: fraction of successful trajectories with any strict alarm < 0.20. '
                           'Primary performance: proportion of unsuccessful trajectories flagged and pre-STOP subset.')


def check():
    lock=read(LOCK)
    del lock['locked_at']
    if lock!=definition():raise RuntimeError('Source or policy differs from frozen protocol')
    return lock

if __name__=='__main__':
    if not LOCK.exists():once(LOCK,dict(locked_at=now(),**definition()))
    print(check()['primary'],sha(LOCK))
