"""Descriptive only. Complete the original denominator without choosing a branch by its outcome."""
from pathlib import Path
import csv
import sys
HERE=Path(__file__).resolve().parent
X=HERE.parent
ROOT=X.parents[2]
Y=ROOT/'outputs'/X.relative_to(ROOT/'experiments')
O=Y.parent/'evo_recovery_v001'
sys.path.insert(0,str(X))
from paired import read,dump,table,compare,describe,compact
REF='run_20261226_03_oracle'
GROUPS={'streamvln':('run_20261226_08_placebo','run_20261218_native_repeat_01/round2'),
        'asenavln':('run_20261226_09_asena','run_20261219_asena_sol_opennav100_01/native')}
ARMS=['original','history','repeat','reverse','residual','stale']


def index(file):
    with file.open() as f:rows=list(csv.DictReader(f))
    assert len(rows)==len({v['eid'] for v in rows})
    return {v['eid']:v for v in rows}


def gather(who):
    data,ref=GROUPS[who]
    manifest=index(X/(REF if who=='streamvln' else data)/'manifest.csv')
    trials=index(X/data/'paired.csv')
    if who=='streamvln':
        original=index(X/'run_20261226_06b_state/paired.csv')
        for k,r in trials.items():
            u=original[k]
            for field in ('scene','h','t','moving','native','original','history','seed'):
                assert r[field]==u[field],(k,field,r[field],u[field])
            r.update({key:v for key,v in u.items() if key not in r})
    assert len(manifest)==100
    assert set(trials)=={e for e,r in manifest.items() if r['status']=='ready'}
    rows=[]
    for e,r in manifest.items():
        old=read(O/ref/f'episode-{e}/result.json')
        assert (old['episode_id'],old['expert'],old['seed'],old['scene'])==(e,who,100,r['scene'])
        active=e in trials
        m=dict(eid=e,seed=100,scene=r['scene'],expert=who,native=old['success'],native_spl=old['spl'],
               t=r['t'],h=r['h'],moves=int(r['moves'] or 0),distance=r['dh'],goal=r['goal_dist'])
        if active:
            v=trials[e]
            assert int(v['native'])==old['success'] and abs(float(v['native_spl'])-old['spl'])<1e-6
            assert int(v['moving'])==int(float(r['goal_dist'])>=3) and int(v['seed'])==100
            m['group']='moving' if int(v['moving']) else 'near'
        else:
            assert r['status']=='never_left'
            m['group']='no_departure'
        for a in ARMS:
            m[a]=int(v[a]) if active else old['success']
            m[a+'_spl']=float(v[a+'_spl']) if active else old['spl']
            if active:m[a+'_first']=v[a+'_first'][0]
        rows.append(m)
    return rows


def metrics(rows):
    out={k:describe(rows,k) for k in ['native',*ARMS]}
    for a,b in [('original','history'),('original','repeat'),('original','residual'),
                ('repeat','history'),('reverse','history'),('native','history'),('original','stale')]:
        out[b+'_vs_'+a]=compare(rows,a,b,ci=True)
    out['first_forward']={a:sum(v.get(a+'_first')=='F' for v in rows) for a in ARMS}
    out['eligible_first']=sum('history_first' in v for v in rows)
    out['changes']=sum(any(v[a]!=v['original'] for a in ARMS) for v in rows)
    out['same_first_opposite_outcome']=sum(v.get('history_first')==v.get('repeat_first') and
                                        v['history']!=v['repeat'] for v in rows)
    return out


def main():
    results={}
    tasks={}
    for who in GROUPS:
        data=gather(who)
        tasks[who]=set(r['eid'] for r in data)
        p=results[who]={}
        for g in ('all','moving','near','treated','no_departure'):
            subset=[r for r in data if g=='all' or r['group']==g or (g=='treated' and r['group']!='no_departure')]
            p[g]=metrics(subset)
        table(HERE/f'{who}.csv',data)
        print(who,'all',*(a+' '+compact(p['all'][a]) for a in ['native',*ARMS]))
        for g in ['moving','near']:
            print(g,'switch',p[g]['changes'],'history vs repeat with same first',p[g]['same_first_opposite_outcome'],
                  'forward counts',p[g]['first_forward'])
    assert tasks['streamvln']==tasks['asenavln']
    dump(HERE/'summary.json',results)


if __name__=='__main__':main()
