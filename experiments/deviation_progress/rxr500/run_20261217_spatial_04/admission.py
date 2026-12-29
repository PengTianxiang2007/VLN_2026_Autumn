"""Select the low-cost retrieval ablation using development data alone."""
import csv
from lite import HERE, BASE, RULES, PRIMARY, ROOT, cohort
from support_report import verify
LOCK = HERE/'admission.json'


def snapshot():
    verify()
    with (HERE/'metrics_open.csv').open() as f:
        data = {(x['version'],x['expert']):x for x in csv.DictReader(f)}
    def passes(name):
        for expert in ('asena','streamvln','both'):
            full = data[name, expert]
            lite = data[name+'-lite', expert]
            if 5*int(lite['alert']) >= int(lite['success']):
                return False
            for k in ('hit','alert','early_hit','early_alert'):
                if (1 if 'alert' in k else -1)*(int(lite[k])-int(full[k]))>1:
                    return False
        return True
    files = [ROOT/'core/evo_recovery/local_views.py', BASE/'extra_lock.json']
    files += [HERE/p for p in ('lite.py','replay_lite.py','score_lite.py','admission.py',
                               'predictions_open.json','metrics_open.csv')]
    return dict(primary=PRIMARY+'-lite',original_primary='M9',admitted=[v for v in RULES if passes(v)],
        rule='OpenNav only. On each expert and overall fewer than 20% of successes alerted. '
             'At most one additional missed failure or alarm on success, both overall and before STOP. '
             'Swap only the initial descriptor. No-link is a diagnostic, not a candidate. '
             'No extra inference. Known D/E history. Never use F for feature or threshold selection.',
        files={str(p.relative_to(ROOT)):cohort.sha(p) for p in files})


def check():
    obj = cohort.read(LOCK)
    obj.pop('created')
    if obj != snapshot():
        raise ValueError('Lightweight observer changed after admission')
    return obj


if __name__=='__main__':
    if not LOCK.exists():
        assert not (BASE/'both_sealed.json').exists()
        cohort.once(LOCK,dict(created=cohort.now(),**snapshot()))
    print(check()['admitted'])
