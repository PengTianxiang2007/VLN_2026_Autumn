"""Import the registered worker, leaving its immutable source and scores in place."""
from pathlib import Path
import sys
LOCAL = Path(__file__).resolve().parent
sys.path.insert(0,str(LOCAL.parent))
from design import (HERE, ROOT, PRIOR, RXR, OLD, OUT, SOURCE, TARGET, utc, read, save,
                    digest, check, config, protocol, register, BATCHES)
WORK = OUT/'rolling'
