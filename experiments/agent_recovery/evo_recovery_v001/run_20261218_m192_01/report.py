"""Render study tables from complete, verified paired score CSVs. No navigation inputs."""
from collections import Counter
from statistics import mean, median
from pairs import HERE, EXPERTS, read
import csv, sys

def rows(name):
    with (HERE/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))

def report(name):
    data=rows(name)
    assert len(data)==len({(r['expert'],r['episode'],r['seed']) for r in data})
    assert all(r['prefix_match'] in ('0','1') for r in data)
    labels=[*EXPERTS,'both']
    for expert in labels:
        sub=[r for r in data if expert in ('both',r['expert'])]
        if not sub:continue
        def values(key):
            return [float(x[key]) for x in sub if x[key]!='']
        def total(key):
            return int(sum(values(key)))
        def sr(k,spl):
            return f'{total(k)}/{len(sub)} ({mean(values(k)):.2%}) | {mean(values(spl)):.4f}'
        diff=Counter(values('change'))
        print(f"| {name} | {expert} | {sr('before','base_spl')} | {sr('after','spl')} | {diff[1]} | {diff[-1]} |")
        flags=[x for x in sub if x['interventions']!='0']
        times=sorted(values('total_s'))
        print('  ',len(sub)-total('prefix_match'),'prefix discrepancies,',len(flags),'episodes,',
              sum(int(r['before'])==0 for r in flags),'on native failures,',total('interventions'),'takeovers,',
              total('external'),'external steps,',total('invalid'),'invalid responses')
        print('  ', 'mean requests/reused/repair/probes/actions/native seconds/current seconds/median/p95',
              *(round(mean(values(k)),2) for k in ('requests','reused','repair_queries','probes','steps','native_s','total_s')),
              round(median(times),2),round(times[(95*len(times)-1)//100],2))
        if flags:
            print('   mean seconds from first takeover',round(mean(values('first_control_to_score_s')),2))

def local(name):
    data=rows(name)
    assert len(data)==len({(r['run'],r['episode'],r['order']) for r in data})
    print(name,'all handoffs',len(data),dict(Counter(r['current'] for r in data)))
    for kind in ('route','stop'):
        hits=[r for r in data if r['kind']==kind and r['order']=='1' and r['prefix_ok']=='1']
        if not hits:continue
        b,c=(Counter(r[k] for r in hits) for k in ('reference','current'))
        print('  ',kind,len(hits),'native',dict(b),'current',dict(c),
              'autonomous delta, episode-weighted bounds',
              round((c['pass']-b['pass']-b['unknown'])/len(hits),4),
              round((c['pass']+c['unknown']-b['pass'])/len(hits),4))
if __name__=='__main__':
    for name in sys.argv[1:]:
        if name.endswith('_local'):
            local(name)
        else:
            report(name)
