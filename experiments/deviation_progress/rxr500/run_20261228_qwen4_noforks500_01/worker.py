import sys
from pathlib import Path
from experiment import OUT,G,bind
session=Path(sys.argv[1]).resolve()
assert session.parent.parent==OUT
bind(session.parent.name)
sys.path.insert(0,str(G))
import worker
assert Path(worker.__file__).resolve()==G/'worker.py'
worker.main()
