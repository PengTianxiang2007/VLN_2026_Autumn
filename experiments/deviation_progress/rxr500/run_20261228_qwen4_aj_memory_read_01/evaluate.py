"""Score paired outputs after replay. The model never reads these tables."""
import csv
import json
from experiment import HERE, OUT, G, load, save, tag, AJ
from core.evo_recovery.m192_memory import history, junctions

def measure(folder, c, r, v):
    data = load(folder/'result.json')
    assert data['sha']==c['sha'] and data['checks']==c['fixed10'] and int(r['seed'])==100
    rows = history(data['memory'])
    forks=junctions(data['memory'])
    if v!='original':
        assert all(set(f)=={'at'} and f['at'] in row['views'] for row in rows for f in row['forks'])
    errors = [e for w in rows for e in w['errors']]
    return dict(tag=tag(c), variant=v, success=int(r['success']), spl=float(r['spl']),
                alarm=int(bool(data['first'])), early=int(data['early']),
                checks=data['checks'], calls=data['calls'], retries=data['technical_retries'],
                with_forks=int(bool(forks)), with_choice=int(any(f.get('choice', 0) for f in forks)),
                forks=len(forks), choices=sum(bool(f.get('choice', 0)) for f in forks),
                fork_windows=sum(bool(w.get('forks')) for w in rows),
                rejected=errors.count('invalid_fork'), downgraded=errors.count('unverified_choice'),
                invalid_proof=errors.count('invalid_proof'), extra_proof=errors.count('extra_proof'),
                unsupported=errors.count('invalid_evidence'))

def summarize(rows):
    total = len(rows)
    res = {k:sum(float(r[k]) if k=='spl' else int(r[k]) for r in rows) for k in list(rows[0])[2:]}
    res['spl'] /= total
    for k in ('alarm','early'):
        res[k+'_success'] = sum(int(r[k])*int(r['success']) for r in rows)
        res[k+'_failure'] = res[k]-res[k+'_success']
    return dict(total=total, **res)

def score(phase, tasks, arms):
    labels = {tag(r):r for r in csv.DictReader((G/'paired.csv').open())}
    folder = HERE/phase
    folder.mkdir(exist_ok=True)
    rows = []
    report = {}
    parts = {'dev':'dev8','valid':'valid2','test':'test1'}
    split = load(HERE/'split.json')
    source = {k:OUT.with_name(AJ.name)/phase_aj/'AJ'/k
              for part,phase_aj in parts.items() for k in split[part]}
    assert set(source)==set(split['all'])=={tag(c) for c in tasks}
    for v in ['original', 'AJ', *arms]:
        src = OUT.with_name(G.name)/'fixed10' if v=='original' else OUT/phase/v
        records = [measure(source[tag(c)] if v=='AJ' else src/tag(c), c, labels[tag(c)], v) for c in tasks]
        report[v] = summarize(records)
        rows.extend(records)
    with (folder/'paired.csv').open('w') as f:
        w = csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    save(folder/'summary.json',report)
    print(json.dumps(report),flush=True)
