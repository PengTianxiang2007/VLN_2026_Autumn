"""Verify the contents of later segment inputs against the stored, individually reviewed entries."""
import ast
import csv
import json
from collections import Counter
from review import HERE, OUT, load

def save_csv(p, rows):
    with p.open('w', encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def summarize(p):
    phase = p.parent.name
    variant = p.name.split('_')[0]
    summary = load(p.parent/'summary.json')[variant]
    source = OUT/phase/variant
    annotations = {(row['tag'],int(row['at'])):row for row in csv.DictReader(p.open())}
    assert len(annotations)==summary['forks']
    records,by_tag=[],[]
    for tag in load(HERE/'split.json')['dev']:
        folder = source/tag
        data = load(folder/'result.json')['memory']['spatiotemporal']
        last,used={},{}
        for i,row in enumerate(data):
            if i and not row['stop'] and row['views'] and last:
                path=folder/f'call-{i:04d}.json'
                req=load(path)['input']
                assert req['kind']=='segment' and req['data']['start']==row['start']
                read=req['data']['prior']['latest_fork']
                assert read == next(reversed(last.values()))[1]
                key = json.dumps(read,sort_keys=True)
                used.setdefault(key,[]).append(dict(file=path.name,start=row['start'],end=row['end'],latest_fork=read))
            for fork in row['forks']:
                last[fork['at']] = (i,fork)
        status=Counter()
        for at,(i,fork) in last.items():
            review=annotations.pop((tag,at))
            assert tuple(int(review[k]) for k in ('at','choice','via'))==tuple(fork[k] for k in ('at','choice','via'))
            assert ast.literal_eval(review['exits'])==fork['exits']
            reads=used.get(json.dumps(fork,sort_keys=True),[])
            item=dict(tag=tag,window=[data[i]['start'],data[i]['end']],row_index=i,
                      fork=fork,reads=reads,assessment=review['assessment'],note=review['note'])
            records.append(item)
            status['stored']+=1
            status['read']+=bool(reads)
            if item['assessment']=='ok':
                status['ok']+=1
                status['ok_read']+=bool(reads)
                status['confirmed_choice']+=bool(fork['choice'])
                status['confirmed_choice_read']+=bool(fork['choice'] and reads)
        by_tag.append(dict(variant=variant,tag=tag,**{k:status[k] for k in (
          'stored','read','ok','ok_read','confirmed_choice','confirmed_choice_read')},
          clean=int(status['stored']>0 and status['stored']==status['ok'])))
    assert not annotations and len(records)==summary['forks']
    dst=p.parent/f'{variant}_readback.json'
    dst.write_text(json.dumps(records,ensure_ascii=False,indent=1)+'\n')
    totals={k:sum(row[k] for row in by_tag) for k in list(by_tag[0])[2:]}
    counts={k:sum(bool(row[k]) for row in by_tag) for k in totals}
    assert counts['stored']==summary['with_forks']
    print(variant,totals,counts)
    return by_tag,dict(phase=phase,variant=variant,**totals,**{k+'_trajectories':v for k,v in counts.items() if k!='clean'})

if __name__=='__main__':
    all_cases,all_metrics=[],[]
    for p in sorted(HERE.glob('dev*/*_inspection.csv')):
        cases,metrics=summarize(p)
        all_cases.extend(cases)
        all_metrics.append(metrics)
    save_csv(HERE/'reviewed_trajectories.csv',all_cases)
    save_csv(HERE/'reviewed_summary.csv',all_metrics)
