import sys
from prepare import HERE, ROOT, read, prepare_case
sys.path.insert(0,str(ROOT))
prepare_case(read(HERE/"cohort_plan.json")["cases"][sys.argv[1]])
