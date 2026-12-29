"""Check whether two strong, contemporaneous route readings help ASENA before STOP."""
from bind import E, LOCAL, PREVIOUS, PREVIOUS_OUT, read
from choices import alarm
import data_options
from meter import describe, save_csv
from stability import totals


if __name__ == '__main__':
    assert not (E / 'predictions.json').exists() and not (LOCAL / 'frozen.json').exists()
    data_options.HERE, data_options.OUT = PREVIOUS, PREVIOUS_OUT
    earlier = read(E/'frozen.json')['policies']
    base = earlier['v105']['asena']
    entries = {'v105':base, 'advance':dict(base, motion='advance_asena')}
    rows = []
    for group in ('dev', 'validation'):
        data = [(i,h,z) for i,h,z in data_options.examples_for(group) if i['expert']=='asena']
        for name, p in entries.items():
            summary = totals([describe(i,h,[alarm(x,p) for x in z]) for i,h,z in data])
            rows.append(dict(group=group,key=name,**p,**summary))
            print(group, name, *(summary[k] for k in ('hit','alert','early_hit','early_alert')))
        if group == 'dev' and not (summary['hit']>=22 and summary['early_hit']>=12
                                   and summary['meets_limit']):
            break
    save_csv(LOCAL / 'asena.csv', rows)
