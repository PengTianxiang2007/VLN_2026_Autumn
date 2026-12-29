"""Snapshot public worker state only. Never open an outcome or a policy log."""
from datetime import datetime, timezone
import csv
import json
from pathlib import Path
import sys
from collections import Counter

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
ROOT = BASE.parents[2]
EXP = ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
REPORT = EXP/'analysis'


def utc(s):
    return datetime.fromisoformat(s.replace('Z','+00:00'))


def scan():
    # Do not traverse per-task subtrees on the network file system.
    parts=('dev','eval','initial','followup','train','open','r2r','rxr','held/open','held/r2r','held/rxr')
    folders=[d for d in EXP.glob('run_*') if d.is_dir()]
    folders+=[d/k for d in folders for k in parts if (d/k).is_dir()]
    files=sorted(p for d in folders for p in d.glob('worker-*.json'))
    all_rows=[]
    for p in files:
        m=json.loads(p.read_bytes())
        if not {'gpu','utc','started','phase','pid'} <= m.keys():continue
        loc=p.parent.relative_to(EXP)
        study=loc.parts[0].split('_')[2]
        phase=m['phase']
        state=phase if phase in ('completed','interrupted','failed') else (
            'in_progress' if Path('/proc/'+str(m['pid'])).exists() else 'no_process')
        marker=utc(m['utc'])
        end=marker if state!='in_progress' else datetime.now(timezone.utc).replace(microsecond=0)
        start=utc(m['started'])
        row=dict(study=study,part='/'.join(loc.parts[1:]),gpu=m['gpu'],expert=m.get('expert'),
                 state=state,pid=m['pid'],start=m['started'],cutoff=end.strftime('%Y-%m-%dT%H:%M:%SZ'),
                 worker_s=int((end-start).total_seconds()),peak_mib=m.get('peak_mib'),
                 phase=phase,block=m.get('block'),eid=m.get('eid'),arm=m.get('arm'),
                 phase_start=m['utc'],phase_s=int((end-marker).total_seconds()) if state=='in_progress' else None,
                 status_file=str(p.relative_to(EXP)))
        all_rows.append(row)
    return all_rows


def dump(name,rows,keys):
    p=REPORT/name
    with p.with_suffix('.part').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    p.with_suffix('.part').replace(p)


if __name__=='__main__':
    REPORT.mkdir(exist_ok=True,parents=True)
    rows=scan()
    live=[v for v in rows if v['state']=='in_progress']
    dump('workers.csv',rows,rows[0].keys())
    dump('active.csv',live,rows[0].keys())
    print('Worker states',dict(Counter(r['state'] for r in rows)))
    for r in sorted(live,key=lambda v:v['gpu']):
        print(r['gpu'],r['study'],r['part'],r['phase'],r['eid'],r['arm'],r['phase_s'],'s')
