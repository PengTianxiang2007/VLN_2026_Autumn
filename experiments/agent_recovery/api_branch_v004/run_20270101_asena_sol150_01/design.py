"""One immutable, outcome-blind schedule for the v004 follow-up."""
import csv
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PRIOR = HERE.parent/'run_20261231_open200_r2r600_01'
RXR = HERE.parent/'run_20261231_rxr300_01'
OUT = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
SOURCE = OUT.parent/PRIOR.name/'asena_r2r300'
OLD = OUT.parent/RXR.name
TARGET = 'asena_rxr300'
sys.path[:0] = [str(HERE), str(PRIOR), str(RXR/'resilience'), str(ROOT)]
from scripts.evo_workers import digest, save, utc
import branches
import metrics
from metrics import check, read

BATCHES = (('A2','A4'), ('A1','A3'), ('B1','B2','B3'), ('C',))


def rounds(ids, points):
    for arms in BATCHES:
        if arms == ('C',):
            yield 'C', arms, [('C',eid) for eid in points]
            continue
        for name, lo, hi in [('pilot',0,5), ('block1',5,50), ('block2',50,100), ('block3',100,150)]:
            tasks = []
            for i in range(lo,hi):
                for j in range(len(arms)):
                    tasks.append((arms[(i+j)%len(arms)], ids[i]))
            yield '-'.join(arms)+'-'+name, arms, tasks


def config(ids):
    return SimpleNamespace(mode='online',expert='asenavln',benchmark='r2r',ids=ids,seed=100,
                           budget=500,max_interventions=3)


def protocol():
    p = read(SOURCE/'launch.json')['protocol']
    check((p['version'],p['expert'],p['benchmark'],p['mode'],p['seed'],p['supervisor_seed'],
           p['budget'],p['rsi'],p['max_interventions'],p['model'],p['effort'],p['service_tier'],
           p['technical_attempts'],p['max_recovery']) ==
          ('api_branch_v004','asenavln','r2r','recovery',100,2,500,False,3,
           'gpt-6.2-sol','high','default',6,15), 'frozen protocol changed')
    return p


def register(write):
    import routes
    routes.credentials()
    p = protocol()
    cohort = metrics.cohort()
    ids = list(cohort)
    check(set(ids) <= set(p['ids']), 'missing reference ID')
    with (HERE/'ablation_matrix.csv').open(encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    check(len(rows)==1050 and len({(r['arm'],r['episode']) for r in rows})==1050 and
          all(r['arm'] in metrics.ARMS and all(r[k]==v for k,v in cohort[r['episode']].items())
              for r in rows), 'registration matrix')
    points = branches.select_points(ids,SOURCE)
    check(len(set(points))==len(points)==29,'C coverage')
    schedule = list(rounds(ids,points))
    check({tuple(item) for _,_,tasks in schedule[:-1] for item in tasks}==
          {(r['arm'],r['episode']) for r in rows},'dispatch matrix')
    source = read(SOURCE/'launch.json')
    for name,val in source['snapshot'].items():
        check(digest(ROOT/name)==val, 'frozen code changed '+name)
    for arm,tasks in [(a,ids) for a in metrics.ARMS]+[('C',points)]:
        path = HERE/arm/'episodes.txt'
        if write and not path.exists():
            path.parent.mkdir(exist_ok=True)
            path.write_text(''.join(e+'\n' for e in tasks))
        if path.exists():
            check(path.read_text().splitlines()==tasks, 'changed list '+arm)
    files = [f for f in HERE.iterdir() if f.suffix in {'.py','.sh'}]
    files += [HERE/n for n in ('ASENA_R2R150.csv','scene_counts.csv','ablation_matrix.csv')]
    files += [HERE/arm/'episodes.txt' for arm in (*metrics.ARMS,'C') if (HERE/arm/'episodes.txt').exists()]
    files += [PRIOR/n for n in ('prepare.py','service.py','routes.py')]
    files += [RXR/n for n in ('resilience/transport.py','resilience/isolation.py','reporting.py','prepare.py')]
    frozen = {str(f.relative_to(ROOT)):digest(f) for f in files}
    record = dict(files=frozen,protocol={k:p[k] for k in ('expert','benchmark','model','effort','service_tier',
        'budget','seed','supervisor_seed','technical_attempts','max_interventions','rsi','stream_prompt_rng')},
        source_launch=digest(SOURCE/'launch.json'),
        ids=ids,points=points,rounds=json.loads(json.dumps(schedule)),full_episodes=1050,continuations=145)
    dest = OUT/'launch.json'
    if write and not dest.exists():
        for name in frozen:
            path = OUT/'source'/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes((ROOT/name).read_bytes())
        git = subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
        save(dest,dict(record,git=git,utc=utc()))
    if dest.exists():
        old = read(dest)
        check(all(old[k]==v for k,v in record.items()),'registration changed, use a new run')
        check(all(digest(OUT/'source'/n)==v for n,v in frozen.items()),'incomplete code snapshot')
    return schedule
