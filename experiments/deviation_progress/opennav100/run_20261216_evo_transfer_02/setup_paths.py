import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
FIRST=HERE.with_name(HERE.name[:-1]+'1')
sys.path.insert(0,str(FIRST))
from common import *
TARGET=OUT.with_name(HERE.name)
