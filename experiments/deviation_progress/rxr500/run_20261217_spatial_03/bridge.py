"""Use the frozen second-round stream through a separate experiment path."""
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
PARENT=HERE.with_name('run_20261217_spatial_02')
sys.path.insert(1,str(PARENT))
from context_api import sources,cohort,ROOT
from context_queries import stream
from review_open import merge
from core.evo_recovery.landmarks import phrases,prompts,descriptions
OUT=cohort.OUT.with_name(HERE.name)
