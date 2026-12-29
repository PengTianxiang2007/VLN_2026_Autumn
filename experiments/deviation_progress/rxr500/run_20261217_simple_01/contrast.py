"""How much would adding the old per-window descriptions change simple alarms?"""
from replay_simple import HERE, OUT, sources, simple, csv, json, save, replay
from collections import Counter

def main():
    labels = {(r['group'],r['key']):r for r in csv.DictReader((OUT/HERE.name/'pairs.csv').open())}
    summary = []
    for group in ('open','D','E'):
        counts = Counter()
        for key,c in sources.fronts(group):
            label = labels[group,key]
            rows = replay(sources.DATA[group],key,c)
            raw = sources.source(group, key)['windows']
            additional = any(a['read']['route']==b['read']['route']=='wrong' and not b['stop']
                             for a,b in zip(raw,raw[1:]))
            counts['extra_calls'] += len(raw)
            counts['added_'+('success' if int(label['success']) else 'fail')] += additional and not int(label['alarm'])
            for limit in (1,1.5):
                hit = any(r['margin']>limit and (r['stop'] or i>0 and rows[i-1]['margin']>limit)
                          for i,r in enumerate(rows))
                counts[str(limit)+'_'+('success' if int(label['success']) else 'fail')] += hit
        summary.append(dict(group=group,**counts))
    save(OUT/HERE.name/'contrast.csv', summary)

    missing = 0
    needed = 0
    incomplete = 0
    folder = OUT/'run_20261217_spatial_02'
    for path in sorted((folder/'rgb').glob('[AS]*.json')):
        actions = json.loads(path.read_text())['actions']
        cached = {(q['t'], q['job']) for q in json.loads((folder/'binary'/path.name).read_text())['requests']}
        expected = {(t,'global' if stop else 'track') for _,t,stop in simple.checkpoints(actions)}
        needed += len(expected)
        missing += len(expected-cached)
        incomplete += bool(expected-cached)
    print(f'F: {missing}/{needed} questions missing, {incomplete} incomplete recordings')

if __name__ == '__main__':
    main()
