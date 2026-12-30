"""Paired RxR-150 continuation of the repeat-deviation controller."""
from pathlib import Path
import os, sys, time, json, hashlib
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
OPEN=HERE.parent/'run_20261230_repeat_open200_01'
RAW=OUT.parent/OPEN.name
PREVIOUS=HERE.parents[1]/'api_branch_v001'
PRIOR=PREVIOUS/'run_20261230_v3b_500_01'
OLD=PREVIOUS/'run_20261230_v3b_rxr_de_01'
PREV=OUT.parents[1]/PREVIOUS.name/OLD.name
INITIAL=PREV.parent/PRIOR.name
ABL=HERE.parents[1]/'codex_branch_v002/run_20261230_v3b_opennav_memory_01'
CTL=RAW/'handover'
GROUPS={'stream_rxr150':('streamvln','rxr',150),'asena_rxr150':('asenavln','rxr',150)}
CAP=15
sys.path[:0]=[str(ROOT),str(HERE),str(OPEN)]
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def utc():return time.strftime('%FT%TZ',time.gmtime())
def save(p,data):
    t=p.with_name('.'+p.name+str(os.getpid()))
    t.write_text(json.dumps(data,ensure_ascii=False,indent=1)+'\n')
    t.replace(p)
def prepare():
    from scripts.evo_workers import freeze
    lock=read(PREVIOUS/'locked.json')
    ids={}
    for g,(expert,bench,n) in GROUPS.items():
        old=PRIOR/g
        launch=INITIAL/g/'launch.json'
        if sha(launch)!=lock['launches'][g]['launch_sha256']:raise RuntimeError('V3-B source changed')
        source=RAW/g.replace('rxr150','open100')/'launch.json'
        frozen=read(source)
        run=HERE/g
        run.mkdir(exist_ok=True)
        for child in ('episodes','workers'):(OUT/g/child).mkdir(parents=True,exist_ok=True)
        files=list(HERE.glob('*.py'))+[HERE/'start.sh',HERE/'efficiency/ledger.py',PREVIOUS/'locked.json']
        for rel,dig in frozen['snapshot'].items():
            path=ROOT/rel
            if sha(path)!=dig:raise RuntimeError('Changed OpenNav dependency '+rel)
            if path.parent not in (OPEN/'stream_open100',OPEN/'asena_open100'):files.append(path)
        for f in ('native.json','episodes.txt'):
            if sha(old/f)!=lock['sha256'][str((old/f).relative_to(ROOT))]:raise ValueError(f)
            dst=run/f
            if not dst.exists():dst.write_bytes((old/f).read_bytes())
            if sha(dst)!=sha(old/f):raise RuntimeError('Cohort changed')
            files.append(dst)
        ref=read(run/'native.json')
        ids[g]=(run/'episodes.txt').read_text().split()
        assert list(ref['episodes'])==ids[g] and len(set(ids[g]))==n
        assert (ref['seed'],ref['expert'],ref['benchmark'],ref['budget'])==(100,expert,bench,500)
        assert sha(ROOT/ref['source'])==ref['source_sha256']
        p=frozen['protocol']
        assert p['expert']==expert and p['max_recovery']==15 and p['seed']==100 and p['supervisor_seed']==2
        p.update(benchmark=bench,ids=ids[g],controller='api_v3b_repeat_'+g,group_order=list(GROUPS),
                 baseline_launch=sha(launch),open_source=sha(source),prerequisite='OpenNav 100 + 100 completed')
        freeze(OUT/g,files,p)
    assert len(set(ids[g]))==150 and len({tuple(v) for v in ids.values()})==1
    return ids
