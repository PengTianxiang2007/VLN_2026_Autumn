import sys
from pathlib import Path
from experiment import OUT,G,bind
session=Path(sys.argv[1]).resolve()
assert session.parent.parent==OUT
bind(session.parent.name)
sys.path.insert(0,str(G))
import worker
assert Path(worker.__file__).resolve()==G/'worker.py'
if len(worker.load(session/'launch.json')['cards']) == 2:
    import paired_gpu
    paired_gpu.execute(session, worker)
else:
    worker.main()
