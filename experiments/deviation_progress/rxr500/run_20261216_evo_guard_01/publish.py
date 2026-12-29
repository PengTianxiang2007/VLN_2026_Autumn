"""Freeze two nested choices before the independent replay. No score lookup for new routes."""
from plan import ROOT,HERE,OUT,sha,read,once,now
from inputs import sp,transfer
from meter import loaded,summary
from policies import flow
from stability import report,result
from operating import risk

def sources():
    old=sp.FIRST/'frozen.json'
    assert read(old)['sources']==transfer.sources()
    prior=sp.HERE/'frozen.json'
    files=[*HERE.glob('*.py'),HERE/'selected.json',old,prior,sp.Z/'locked.json']
    files.extend(ROOT/name for name in read(sp.Z/'locked.json')['source_hashes'])
    files.extend([*(sp.FIRST/name for name in ['engine.py','common.py','policy.py','transfer.py']),
                  sp.Z/'run_rxr.py',sp.HERE/'setup_paths.py',sp.HERE/'reconcile.py'])
    return {str(p.relative_to(ROOT)):sha(p) for p in files}

def main():
    proposal=read(HERE/'selected.json')
    modes=proposal['settings']
    jobs=proposal['evidence']
    assert [m['name'] for m in modes]==['v58','strict','primary']
    assert modes[0]==dict(name='v58',version=58,early=2,terminal=2)
    if 'lazy_trail' in proposal['features']:
        assert set(m['version'] for m in modes[1:])<={72,74,75,77,78,82}
    for label,groups in [('development',['dev']),('validation',['a','b'])]:
        records=[]
        for g in groups:
            data=loaded(g,jobs)
            for i,h,c,e in data:
                seq=list(flow(h,c,e))
                for m in modes:records.append(result(i,h,seq,m))
                for x in seq:
                    test='terminal' if x['stop'] else 'early'
                    if risk(x,modes[1]['version'])>=modes[1][test]:
                        assert risk(x,modes[2]['version'])>=modes[2][test]
            if g!='dev':
                for name in ('strict','primary'):
                    v=summary([r for r in records if r['group']==g and r['name']==name])
                    assert 5*v['alert']<v['success']
        report(records,modes,label)
    frozen=dict(proposal,locked_at=now(),sources=sources(),plan=sha(HERE/'independent.json'),
                seed=2,temperature=0,model='Qwen3.8-27B-FP8',navigation_seed=100,
                selection=sha(HERE/'validation_metrics.csv'))
    assert not (OUT/'base').exists()
    once(HERE/'locked.json',frozen)
    print('Frozen',sha(HERE/'locked.json'))
if __name__=='__main__':main()
