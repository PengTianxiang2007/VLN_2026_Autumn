"""Assemble both panels without choosing thresholds or rescoring an episode."""
from collections import defaultdict
import csv
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from cohorts import PREVIOUS, read
from evaluate_profiles import verify
from meter import save_csv
from stability import totals

EXPERTS = ('asena', 'streamvln', 'combined')
GROUPS = {'dev':'cached', 'a':'A', 'validation':'A', 'b':'B'}
TESTS = [('A','asena'), ('A','streamvln'), ('B','streamvln'),
         ('D','asena'), ('D','streamvln'), ('E','asena'), ('E','streamvln')]
DETAILS = ('calls', 'until_first', 'call_seconds', 'until_first_seconds', 'median_seconds',
           'p90_seconds', 'early_with_5_forward', 'success_with_5_forward')
BASELINES = {'v58':'基础分段监督', 'v72':'原候选', 'v82':'保守复核', 'v84':'低调用量',
             'v100':'统一规则', 'v101':'阶段复核与主动检查', 'v102':'地标顺序与主动检查'}


def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def wide_d(folder):
    # A wide review is the union of the v58 weak signals and the strict
    # alarms of the candidate. This identity also holds before a proposed STOP.
    weak = {r['key']:r for r in rows(PREVIOUS/'paired_wide_cases.csv') if r['version']=='v58'}
    buckets = defaultdict(list)
    for r in rows(folder/'retrospective_D_cases.csv'):
        b = weak[r['key']]
        assert all(b[k]==r[k] for k in ('episode','expert','success'))
        item = dict(r, success=int(r['success']), spl=float(r['spl']),
                    alarm=max(int(r['alarm']),int(b['alarm'])), early=max(int(r['early']),int(b['early'])))
        for scope in (r['expert'], 'combined'):
            buckets[r['version'],scope].append(item)
    known = {(r['version'],r['expert']):r for r in rows(PREVIOUS/'paired_wide_metrics.csv')}
    for key, part in buckets.items():
        result = totals(part)
        if key in known:
            assert all(result[k]==int(known[key][k]) for k in ('hit','alert','early_hit','early_alert'))
        yield dict(version=key[0],expert=key[1],**result)


def make():
    main = verify()
    names = dict(BASELINES)
    label = {v:'control' for v in names}
    metrics, intervals, repeat, omission = {}, {}, {}, defaultdict(list)

    def add(b, mode, r):
        v, e = r['version'], r['expert']
        data = dict(batch=b, mode=mode, version=v, expert=e)
        for key in ('n','fail','success','hit','alert','early_hit','early_alert'):
            data[key] = int(r[key])
        for key in ('sr','spl','recall','rate','precision','early_recall','early_rate'):
            data[key] = float(r[key])
        data.update({k:(float(r[k]) if r.get(k) not in ('',None) else '') for k in DETAILS})
        assert data['n']==data['fail']+data['success']
        assert data['early_alert']<=data['alert']<=data['success']
        assert data['early_hit']<=data['hit']<=data['fail']
        assert metrics.setdefault((v,b,e,mode),data)==data

    for folder, panel in ((BASE,'main'),(BASE/'early','early')):
        choices = read(folder/'selection.json')
        for v in choices['choices']:
            names[v['id']] = v['label']
            label[v['id']] = panel
        for mode, prefix in [('strict',''), ('wide','wide_')]:
            for r in rows(folder/('screened_'+prefix+'metrics.csv')):
                add(GROUPS[r['group']], mode, r)
            for r in rows(folder/('paired_'+prefix+'metrics.csv')):
                add('E', mode, r)
            for r in rows(folder/'checks'/(prefix+'metrics.csv')):
                add('replay', mode, r)
        for r in rows(folder/'retrospective_D.csv'):
            add('D', 'strict', r)
        for r in wide_d(folder):
            add('D', 'wide', r)
        for r in rows(folder/'paired_scene_intervals.csv'):
            key = (r['version'],r['expert'],r['metric'])
            assert intervals.setdefault(key,r)==r
        for r in rows(folder/'checks/old_vs_fresh.csv'):
            key = (r['version'], r['expert'])
            assert repeat.setdefault(key,r)==r
        for r in rows(folder/'paired_omissions.csv'):
            omission[(r['version'],r['expert'])].append(float(r['rate']))
    assert set(names)==set(main['policies']) | set(read(BASE/'early/frozen.json')['policies'])
    result = []
    for v in sorted(names, key=lambda x:int(x[1:])):
        def get(b, e='combined', mode='strict'):
            return metrics[v,b,e,mode]
        tested = [get(*k) for k in TESTS]
        bad = [r['batch']+'-'+r['expert'] for r in tested if 5*r['alert']>=r['success']]
        worst = max(tested, key=lambda r:r['alert']/r['success'])
        margin = min((r['success']-1)//5-r['alert'] for r in tested)
        item = dict(version=v, panel=label[v], method=names[v], primary=(v==main['pre_test_primary']),
                    qualifies=not bad, failed_groups=' '.join(bad),
                    max_rate=worst['rate'], worst_batch=worst['batch']+'-'+worst['expert'],
                    min_spare=margin, OpenNav_agreed=int(repeat[v,'combined']['agreed']))
        for b,e in TESTS+[('E','combined'),('D','combined')]+[
                (b,e) for b in ('replay','cached') for e in EXPERTS]:
            r = get(b,e)
            prefix = b+'_'+e+'_'
            for k in ('hit','fail','alert','success','early_hit','early_alert','recall','rate'):
                item[prefix+k] = r[k]
        for e in EXPERTS:
            flips = repeat[v,e]
            old, new = get('cached',e), get('replay',e)
            consistently_detected = new['hit']-int(flips['fail_alarm_01'])
            ever_flagged = new['alert']+int(flips['success_alarm_10'])
            assert consistently_detected == old['hit']-int(flips['fail_alarm_10'])
            assert ever_flagged == old['alert']+int(flips['success_alarm_01'])
            item['OpenNav_'+e+'_hit_both_runs'] = consistently_detected
            item['OpenNav_'+e+'_alert_either_run'] = ever_flagged
            item['E_'+e+'_worst_omission'] = max(omission[v,e])
            for what in ('recall','success_alarm'):
                for k in ('lo','hi'):
                    item['E_'+e+'_'+what+'_'+k] = float(intervals[v,e,what][k])
        for k in DETAILS:
            item['E_'+k] = get('E')[k]
        for k in ('hit','alert','early_hit','early_alert'):
            item['E_wide_'+k] = get('E','combined','wide')[k]
        result.append(item)
    assert len(metrics)==30*len(result)
    save_csv(BASE/'version_comparison.csv', result)
    save_csv(BASE/'metrics_long.csv', list(metrics.values()))
    payload = dict(versions=result, metrics=list(metrics.values()))
    template = (BASE/'checks/view.html.in').read_text()
    assert template.count('PAYLOAD')==1
    blob = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    (BASE/'results.html').write_text(template.replace('PAYLOAD', blob))
    for item in result:
        print(item['version'], item['failed_groups'] or 'pass', 'E', item['E_combined_hit'],
              item['E_combined_alert'], 'OpenNav', item['replay_combined_hit'], item['replay_combined_alert'])


if __name__=='__main__':
    make()
