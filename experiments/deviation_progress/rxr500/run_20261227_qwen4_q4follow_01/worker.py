"""Entry point for one single-GPU worker. The scheduler sets the stage via its output path."""
import sys
from pathlib import Path
from protocol import OUT,bind,Q4
session=Path(sys.argv[1]).resolve()
assert session.parent.parent==OUT
bind(session.parent.name)
sys.path.insert(0,str(Q4))
import worker
assert Path(worker.__file__).resolve()==Q4/'worker.py'
worker.main()
