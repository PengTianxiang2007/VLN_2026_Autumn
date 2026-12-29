"""Describe a sealed menu. This program has no hooks for changing a policy."""
import csv
import random
from collections import Counter, defaultdict
from cohorts import HERE, OUT, SAMPLE, read, sha
from evaluate_profiles import verify
from meter import save_csv
from stability import totals


def load(name):
    with (HERE/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


def passes(record):
    return 5*int(record['alert']) < int(record['success'])


def compare(frozen):
    old = load('screened_metrics')
    new = load('paired_metrics')
    omitted = load('paired_omissions')
    labels = {r['id']:r['label'] for r in read(HERE/'selection.json')['choices']}
    rows = []
    for version in frozen['policies']:
        trial = {(r['group'],r['expert']):r for r in old if r['version']==version}
        test = {r['expert']:r for r in new if r['version']==version}
        assert len(trial)==6 and len(test)==3
        validation = [trial['validation','asena'],trial['a','streamvln'],trial['b','streamvln']]
        row = dict(version=version,label=labels.get(version,'对照'),candidate=version in labels,
                   pre_test_primary=frozen['pre_test_primary']==version,
                   passes_validation=all(map(passes,validation)),
                   passes_test=all(passes(test[k]) for k in ('asena','streamvln')))
        row['eligible'] = row['passes_test'] and row['passes_validation']
        if version in labels:
            assert row['passes_validation'] and int(trial['dev','asena']['hit'])>14
        for e,prefix in [('asena','asena'),('streamvln','stream'),('combined','total')]:
            for c in ('hit','fail','alert','success','early_hit','early_alert','recall','rate'):
                row['dev_'+prefix+'_'+c] = trial['dev',e][c]
                row['test_'+prefix+'_'+c] = test[e][c]
            part = [r for r in omitted if r['expert']==e and r['version']==version]
            assert part
            row['test_'+prefix+'_max_omission_rate'] = max(float(r['rate']) for r in part)
            row['test_'+prefix+'_spare'] = int(test[e]['max_allowed'])-int(test[e]['alert'])
        for name,r in zip(('asena_a','stream_a','stream_b'),validation):
            for c in ('hit','fail','alert','success','recall','rate'):
                row['validation_'+name+'_'+c] = r[c]
        for c in ('precision','balanced_accuracy','f1','calls','until_first','call_seconds',
                  'early_with_5_forward','success_with_5_forward','median_remaining_actions'):
            row['test_'+c] = test['combined'][c]
        rows.append(row)
    save_csv(HERE/'comparison.csv',rows)
    for r in rows:
        print(r['version'],r['label'],'pass' if r['eligible'] else 'over limit',
              'dev',r['dev_total_hit'],r['dev_total_alert'],
              'paired',r['test_total_hit'],r['test_total_alert'],
              'success groups',r['test_asena_rate'],r['test_stream_rate'])
    return rows


def check_navigation(cases):
    """Use the same recorded labels for native and shadow. Count matched routes once."""
    labels = {}
    groups = defaultdict(dict)
    for r in cases:
        key,version = r['key'],r['version']
        native = tuple(r[k] for k in ('scene','episode','expert','success','spl'))
        assert labels.setdefault(key,native)==native
        assert key not in groups[version]
        groups[version][key]=r
    assert all(set(x)==set(labels) for x in groups.values()) and len(labels)==300
    for j in range(1,151):
        assert labels['A%03d'%j][:2] == labels['S%03d'%j][:2]
    return groups


def rates_by_scene(groups):
    # A bootstrap draw contains the same scenes and routes for every policy.
    # ASENA and StreamVLN on the same route always travel together in a draw.
    scenes = sorted({r['scene'] for r in groups['v72'].values()})
    rng = random.Random(100)
    draws = [tuple(Counter(rng.choices(range(len(scenes)),k=len(scenes))).items())
             for _ in range(4000)]
    def interval(values):
        v = sorted(values)
        assert len(v)>=3900
        return round(v[int(.025*len(v))],5),round(v[int(.975*len(v))-1],5)
    out=[]
    for expert in ('asena','streamvln','combined'):
        for outcome,name in (('0','recall'),('1','success_alarm')):
            distributions={}
            counts={}
            for version,records in groups.items():
                kept = [r for r in records.values() if r['success']==outcome and
                        (expert=='combined' or r['expert']==expert)]
                n = Counter(r['scene'] for r in kept)
                k = Counter(r['scene'] for r in kept if r['alarm']=='1')
                base=[n[s] for s in scenes]
                pos=[k[s] for s in scenes]
                counts[version]=sum(pos)/sum(base)
                samples=[]
                for draw in draws:
                    size=sum(base[j]*m for j,m in draw)
                    if size:
                        samples.append(sum(pos[j]*m for j,m in draw)/size)
                distributions[version]=samples
            for version,sample in distributions.items():
                low,high=interval(sample)
                r=dict(version=version,expert=expert,metric=name,scenes=len(scenes),
                       draws=len(sample),estimate=round(counts[version],5),lo=low,hi=high)
                for other in ('v72','v82'):
                    diff=[u-v for u,v in zip(sample,distributions[other])]
                    lower,upper=interval(diff)
                    r['minus_'+other]=round(counts[version]-counts[other],5)
                    r['lo_vs_'+other]=lower
                    r['hi_vs_'+other]=upper
                out.append(r)
    save_csv(HERE/'paired_scene_intervals.csv',out)


def without_reversed_routes(groups):
    flags=read(HERE/'overlap_flags.json')
    assert flags['plan']==sha(SAMPLE)
    rows=[]
    for version,records in groups.items():
        base=[]
        for record in records.values():
            if record['episode'] in flags['excluded']:
                continue
            r=record.copy()
            for k in ('success','alarm','early'):
                r[k]=int(r[k])
            r['spl']=float(r['spl'])
            base.append(r)
        assert len({r['episode'] for r in base})*2==len(base)
        for expert in ('asena','streamvln','combined'):
            group=[r for r in base if expert=='combined' or r['expert']==expert]
            rows.append(dict(version=version,expert=expert,**totals(group)))
    save_csv(HERE/'no_overlap_metrics.csv',rows)


def consistency():
    frozen=verify()
    seal=read(HERE/'paired_sealed.json')
    manifest=read(HERE/'predictions.json')
    assert seal['plan']==sha(SAMPLE) and manifest['policy']==sha(HERE/'frozen.json')
    assert set(manifest['files'])==set(seal['truth'])==set(seal['front'])
    for k,digest in manifest['files'].items():
        assert sha(OUT/'predictions'/(k+'.json'))==digest
        assert sha(OUT/'scores'/(k+'.json'))==seal['truth'][k]
    groups=check_navigation(load('paired_cases'))
    assert groups.keys()==frozen['policies'].keys()
    compare(frozen)
    without_reversed_routes(groups)
    rates_by_scene(groups)


if __name__=='__main__':
    consistency()
