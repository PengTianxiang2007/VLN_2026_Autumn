"""Read-only post-evaluation check. Reuse the same holdout lock as report.py."""
import gzip
import json
from report import load_records,ASSET,OUT,HERE,ROOT
from physical_audit import audit

if __name__=='__main__':
    data=sum(load_records(),[])
    tasks={str(e['episode_id']):e for e in json.load(gzip.open(ASSET/'r2r/val_unseen/val_unseen.json.gz'))['episodes']}
    audit(data,tasks,ROOT,HERE if len(data)==197 else OUT,
          {'development':['first','second'],'holdout':['holdout']})
