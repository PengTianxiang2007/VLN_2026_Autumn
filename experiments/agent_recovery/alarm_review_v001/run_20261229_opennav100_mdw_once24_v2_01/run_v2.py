"""Run an isolated V2 cohort with the locked V1 request, parser and process queue."""
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.with_name('run_20261229_opennav100_mdw_once18_01')
sys.path.insert(0,str(BASE))
import evaluate as frozen
from common import ROOT, read, save, digest, utc
from core.evo_recovery import alarm_review_v2 as v2

BASE_OUT = frozen.OUT
OUT = BASE_OUT.with_name(HERE.name)
WORKERS = 10


def prepare():
    pointer = read(HERE.parents[1]/'current_best.json')['alarm_review']
    assert digest(BASE/'locked.json') == pointer['lock_sha256']
    baseline = read(BASE/'locked.json')['policy']
    for name, expected in baseline['sources'].items():
        assert digest(ROOT/name)==expected, name
    assert baseline['manifest']==digest(BASE_OUT/'manifest.json')
    assert (frozen.MODEL,frozen.EFFORT,frozen.SYSTEM,frozen.ENDPOINT)==(
        baseline['model'],baseline['effort'],baseline['system'],baseline['endpoint'])
    files=[Path(__file__).resolve(),Path(v2.__file__).resolve()]
    sources={**baseline['sources'],**{str(f.relative_to(ROOT)):digest(f) for f in files}}
    policy=dict(baseline,sources=sources,max_images=v2.MAX_IMAGES,selector='alarm_review_v2.prepare_input')
    if not (HERE/'launch.json').exists():
        shutil.copyfile(BASE_OUT/'manifest.json',OUT/'manifest.json')
        shutil.copytree(BASE_OUT/'snapshots',OUT/'snapshots',dirs_exist_ok=True)
        for name in sources:
            dest=OUT/'source'/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/name,dest)
        save(OUT/'policy.json',policy)
        save(HERE/'launch.json',dict(utc=utc(),base=read(BASE/'locked.json')['base'],
             control=BASE.name,lock=pointer['lock_sha256'],workers=WORKERS,policy=digest(OUT/'policy.json'),
             **{k:v for k,v in policy.items() if k!='system'}))
    assert read(OUT/'policy.json')==policy
    assert digest(OUT/'policy.json')==read(HERE/'launch.json')['policy']
    assert digest(OUT/'manifest.json')==baseline['manifest']
    entries=read(OUT/'manifest.json')['entries']
    assert len({e['tag'] for e in entries})==len(entries)==200
    assert sum('frame' in e for e in entries)==121
    jobs=[]
    for e in entries:
        path=OUT/'episodes'/e['tag']/'decision.json'
        if path.exists():
            continue
        if 'frame' in e:
            jobs.append(e)
        else:
            save(path,dict(tag=e['tag'],status='no_alarm',calls=0))
    return jobs


if __name__=='__main__':
    # The original process pool forks after initialization. All overrides are local to this run.
    frozen.OUT=OUT
    frozen.WORKERS=WORKERS
    frozen.prepare=prepare
    frozen.prepare_input=v2.prepare_input
    sys.exit(frozen.main())
