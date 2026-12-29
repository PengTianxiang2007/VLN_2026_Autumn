"""Supplemental fixed menu. Reuse the exact observed calls from the first panel."""
from bind import E, LOCAL, PREVIOUS, PREVIOUS_OUT, ROOT, OUT, now, once, read, sha
import runpy
import sys
from pathlib import Path
from choices import alarm, profile
from observations import observe
from runtime import combined
import data_options
import evaluate_profiles as ev

WORK = OUT / 'early'


def policies(previous):
    picked = {v:previous[v] for v in ('v72','v82','v105')}
    asena = previous['v105']['asena']
    options = (
        ('v115', '分段分歧时提前复核', asena, 'recheck', 'verified'),
        ('v116', '两条原始提示和路线判断相互印证', asena, 'two_readings', 'verified'),
        ('v117', '两位专家均主动检查新视角', dict(asena, motion='advance_asena'),
         'no_advance', 'pending'),
    )
    names = []
    for version, label, a, motion, end in options:
        picked[version] = dict(asena=a, streamvln=profile(motion, 1., end, 1.5))
        names.append(dict(id=version, label=label))
    return picked, names


def check_prefix(rules):
    from compare_prefix import archive
    ev.OUT = PREVIOUS_OUT
    for group in ('dev', 'a', 'b', 'validation'):
        count = 0
        for meta, windows, c, e in data_options.sample(group):
            k = meta['key']
            if group == 'validation':
                phases = read(PREVIOUS_OUT/'readings'/(k+'.json'))['phases']
                calls = ev.Archive(k, phases)
            else:
                calls = archive(k, group)
            facts = list(observe(windows, c, e))
            for version, by_expert in rules.items():
                p = by_expert[meta['expert']]
                observed = calls.run(c, windows, e, p)
                assert observed['alarms'] == [j for j,x in enumerate(facts) if alarm(x,p)], (version,k)
                assert observed['watch'] == [j for j,x in enumerate(facts) if x['base'] or alarm(x,p)]
            count += 1
        print(now(), group, 'matched', count)


def lock(main):
    import release
    assert not (E/'predictions.json').exists() and not (LOCAL/'frozen.json').exists()
    rules, names = policies(main['policies'])
    features = combined([p for pair in rules.values() for p in pair.values()])
    assert set(features) <= set(main['features'])
    # Point the original comparison writer at this directory only.
    release.HERE = LOCAL
    data_options.HERE, data_options.OUT = PREVIOUS, PREVIOUS_OUT
    rows = release.evaluate(['dev', 'a', 'b', 'validation'], rules)
    for name in names:
        items = [r for r in rows if r['version']==name['id']]
        assert len(items)==6 and all(r['meets_limit'] for r in items)
        stream = [r for r in items if r['expert']=='streamvln']
        dev = next(r for r in stream if r['group']=='dev')
        assert dev['hit']>=37 and dev['early_hit']>=25
        assert sum(r['hit'] for r in stream if r['group'] in ('a','b'))>=69
        a = next(r for r in items if r['expert']=='asena' and r['group']=='dev')
        assert a['hit']>=22
        print(name['id'], 'development', a['hit'], dev['hit'], 'early', a['early_hit'], dev['early_hit'])
    check_prefix(rules)
    for file, obj in [('selection.json', dict(choices=names,pre_test_primary='v115')),
                      ('overlap_flags.json', read(E/'overlap_flags.json'))]:
        once(LOCAL/file, obj)
    sources = main['sources'].copy()
    paths = [E/'frozen.json', E/'checks/development.py', *LOCAL.glob('*.py'),
             *[LOCAL/p for p in ('screen.csv','confirm.csv','asena.csv','selection.json',
                                  'overlap_flags.json','screened_metrics.csv')]]
    sources.update({str(p.relative_to(ROOT)):sha(p) for p in paths})
    assert not (E/'predictions.json').exists()
    once(LOCAL/'frozen.json',dict(main,locked_at=now(),pre_test_primary='v115',
         scope='Supplementary early warnings only. Main panel v105 unchanged. '
               'No E outcomes, call content or route-level predictions used to design this panel.',
         policies=rules, features=features, sources=sources))
    print(now(), 'supplement locked', sha(LOCAL/'frozen.json'))


def attach(src, target, names):
    # Only existing, completed inputs are linked. Predictions and score tables
    # are written to the supplement's own directories.
    target.mkdir(exist_ok=True, parents=True)
    for name in names:
        assert (src/name).is_dir()
        link = target/name
        if not link.exists():
            link.symlink_to((src/name).resolve(), target_is_directory=True)
        assert link.is_symlink() and link.resolve() == (src/name).resolve()


def compare_decisions(first, second, keys):
    for k in keys:
        old, new = [read(folder/'predictions'/(k+'.json')) for folder in (first, second)]
        for v in ('v72','v82','v105'):
            assert new['decisions'][v] == old['decisions'][v], (k,v)
    print(now(), 'original decisions and workload unchanged', len(keys))


def run(mode):
    assert ev.HERE == E and ev.OUT == OUT
    main = ev.verify()
    if mode=='lock':
        return lock(main)
    ev.HERE, ev.OUT = LOCAL, WORK
    frozen = ev.verify()
    if mode=='D':
        import retrospective
        retrospective.HERE = LOCAL
        retrospective.make()
    elif mode=='predict':
        assert not (E/'paired_metrics.csv').exists()
        first = read(E/'predictions.json')
        assert first['policy']==sha(E/'frozen.json')
        attach(OUT, WORK, ['rgb', 'readings', 'json_pass', 'binary', 'stage'])
        if not (LOCAL/'paired_sealed.json').exists():
            once(LOCAL/'paired_sealed.json', read(E/'paired_sealed.json'))
        assert sha(LOCAL/'paired_sealed.json') == first['cohort']
        ev.apply()
        compare_decisions(OUT, WORK, first['files'])
    elif mode=='score':
        import report
        assert (E/'paired_metrics.csv').exists()
        attach(OUT, WORK, ['scores'])
        ev.score_paired()
        report.HERE, report.OUT = LOCAL, WORK
        report.consistency()
    elif mode=='dev':
        sys.path.insert(1, str(E/'checks'))
        import development
        assert (E/'checks/metrics.csv').exists()
        development.HERE = LOCAL/'checks'
        development.HERE.mkdir(exist_ok=True)
        development.WORK = WORK/'development'
        attach(OUT/'development', development.WORK, development.PHASES)
        cases = development.examples('dev')[0]
        if not (development.HERE/'predictions.json').exists():
            development.predict(cases, frozen)
        compare_decisions(OUT/'development', development.WORK, cases)
        development.score(cases, frozen)
    elif mode=='replay':
        sys.argv = [str(PREVIOUS/'replay_policy.py')] + sys.argv[2:]
        runpy.run_path(sys.argv[0], run_name='__main__')
    else:
        raise ValueError(mode)


if __name__=='__main__':
    run(sys.argv[1])
