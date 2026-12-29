"""True motion recovery: controlled handoff with annotation-derived progress."""
import sys
from prepare import HERE,ROOT,OUT
sys.path.insert(0,str(ROOT))
from scripts.evo_replay import evaluate

if __name__=='__main__':
    evaluate(HERE,OUT,['run.py','prepare.py','fetch_alignment.py','align.py','manifest.csv','cuts.csv'],
             '1993741c6a0a24678677e77007a071c819e0a6f3e275dc130e774ba7063f2f1e',60,
             ('original','residual','overshoot','stale'))
