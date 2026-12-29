"""The landmark extension only advances if it improves the development tradeoff."""
from dataclasses import asdict
from pathlib import Path
import csv,sys
from bridge import cohort,ROOT,OUT,HERE,PARENT
from select_policy import PANEL
from support_report import verify as parent_verify
LOCK=HERE/'locked.json'


def screen():
    with (HERE/'metrics_open.csv').open() as f:
        rows={(r['version'],r['expert']):r for r in csv.DictReader(f)}
    def count(v,k,e='both'):return int(rows[v,e][k])
    def eligible(v):
        # Same operating target for every version. Do not trade away detection
        # on one expert or turn an earlier alarm into a STOP-only result.
        for e in ('asena','streamvln'):
            if count(v,'passes',e)!=1 or count(v,'hit',e)<count('v106','hit',e):return False
        diffs=[sign*(count(v,k)-count('M13',k)) for sign,k in
                [(1,'hit'),(-1,'alert'),(1,'early_hit'),(-1,'early_alert')]]
        return min(diffs)>=0 and max(diffs)>0
    candidates=[v for v in PANEL if eligible(v)]
    return sorted(candidates,key=lambda v:(-count(v,'hit'),count(v,'alert'),-count(v,'early_hit'),
                         count(v,'early_alert'),count(v,'extra'),v))[:1]


def snapshot():
    parent_verify()
    names=['bridge.py','encode.py','index_views.py','compare_views.py','interrogate.py',
           'select_policy.py','compare.py','choose.py','metrics_open.csv','live.py']
    files=[HERE/name for name in names]+[ROOT/'core/evo_recovery/landmarks.py',
                                         PARENT/'extra_lock.json',PARENT/'frozen.json']
    return dict(files={str(p.relative_to(ROOT)):cohort.sha(p) for p in files},
                screening='OpenNav 200 only. Use M13 as reference. None of failure hits, successful alerts, '
                'early failure hits or early successful alerts may get worse and at least one must improve. '
                'Strict success alerts below 20% per expert with no fewer failure hits than v106 per expert. '
                'Advance at most one, ranked by hits, fewer alerts, early hits, fewer early alerts and calls. '
                'Uniform selection is an equal-size diagnostic control, never a candidate. No F outcomes '
                'or F example analysis to choose. M9 remains the primary. D/E are retrospective.',
                candidates={k:asdict(p) for k,p in PANEL.items()},finalists=screen())


def verify():
    stored=cohort.read(LOCK)
    stored.pop('created')
    assert stored==snapshot()


def finalists():
    return cohort.read(LOCK)['finalists']


if __name__=='__main__':
    if not LOCK.exists():cohort.once(LOCK,dict(created=cohort.now(),**snapshot()))
    verify()
    print('landmark selection',finalists(),cohort.sha(LOCK))
