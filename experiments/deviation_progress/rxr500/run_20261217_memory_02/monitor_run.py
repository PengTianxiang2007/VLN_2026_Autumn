"""Print processing coverage without agent output, labels or estimated outcomes."""
import json,sys
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone
here=Path(__file__).resolve().parent
out=here.parents[3]/'outputs/deviation_progress/rxr500'/here.name
d=out/'base'
todo=[]
for g,k,n in json.loads((d/'manifest.json').read_text()):
    f=d/(g+'_'+k)
    ticks=f/'requests.jsonl'
    done=len(ticks.read_text().splitlines()) if ticks.is_file() else 0
    todo.append((g,k,n,done,(f/'result.json').is_file()))
print(datetime.now(timezone.utc).isoformat(timespec='seconds'),sum(x[-1] for x in todo),'of',len(todo),
      'answered',sum(x[3] for x in todo),'of',sum(x[2] for x in todo),
      'max left',max(x[2]-x[3] for x in todo))
print(Counter(x[0] for x in todo if x[-1]))
