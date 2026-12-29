"""Separate historical exposure from the paired test without changing its membership.

The planned subsets use episode and path metadata only. No action, score or model
output is consulted before the main and supplementary prediction tables are sealed.
"""
from pathlib import Path
import sys
from reserve import ref,read,PLAN,HERE,ROOT,sha,once,now,zipped
import csv
from collections import Counter
from summarize import load,summary,write

LEGACY=ROOT/'experiments/crossing_analysis/rxr_seed2_400/run_20261123_01/exports/random30_20261123_01/sample.json'
LOCK=HERE/'overlap_protocol.json'


def marks(e):
    route,path,ends,text=ref.tokens(e)
    return route,path,(ends[0],min(ends[1:],ends[:0:-1])),text


def roster():
    sources,raw,_,_=ref.earlier()
    all_rows={str(r['episode_id']):r for r in raw}
    legacy400={str(x['episode_id']) for x in read(sources[1])['episodes']}
    legacy30=set(map(str,read(LEGACY)['episode_ids']))
    assert len(legacy30)==30 and legacy30<=legacy400
    recent={'4'}
    for file in [sources[0]]+sources[2:]+[ref.SAMPLE]:
        data=read(file)
        records=([e for batch in data['lanes'].values() for e in batch] if 'lanes' in data else
                 data.get('episodes') or data.get('rxr') or data['paired'])
        recent.update(str(e['episode_id']) for e in records)
    def known(ids,extra=()):
        return list(map(set,zip(*(marks(e) for e in [all_rows[k] for k in ids]+list(extra)))))
    blocked=known(recent,zipped(ref.RES/'opennav100/rand100.json.gz'))
    a,b=known(legacy400),known(legacy30)
    result=[]
    for sample in read(PLAN)['paired']:
        k=sample['episode_id']
        clues=marks(all_rows[k])
        def overlaps(table):return any(token in used for token,used in zip(clues,table))
        assert k not in recent and not overlaps(blocked)
        for x,y in zip(clues,blocked):y.add(x)
        assert overlaps(a)==sample['historical_navigation_overlap']
        result.append(dict(episode=k,old400_id=int(k in legacy400),old400_related=int(overlaps(a)),
                            old30_id=int(k in legacy30),old30_related=int(overlaps(b))))
    return result


def protocol():
    rows=roster()
    return dict(criterion='Keep F exactly as registered. Also report the same predictions after excluding all '
                 'routes related to the earlier November 30, and on the smaller subset unrelated to '
                 'the November 400. Related means matching ID, scene+trajectory, full reference path or '
                 'endpoints in either direction, or normalized text. No scene-disjoint claim. No new selection.',
                 sources=dict(audit=sha(Path(__file__)),plan=sha(PLAN),old30=sha(LEGACY)),
                 scheduled_150={field:sum(r[field] for r in rows[:150])
                                for field in ('old400_id','old400_related','old30_id','old30_related')},
                 metadata=rows)


def evaluate():
    record=read(LOCK)
    record.pop('created')
    assert protocol()==record
    assert (HERE/'both_sealed.json').is_file()
    assert (HERE.with_name('run_20261217_spatial_03')/'predictions_F.json').is_file()
    panels=load('F')
    reference=panels['v106']
    ids={x['episode'] for x in reference.values()}
    assert len(ids)==150
    used=[r for r in record['metadata'] if r['episode'] in ids]
    assert len(used)==150
    write(HERE/'exposure_F.csv',used)
    print('actual',[(k,sum(r[k] for r in used)) for k in record['scheduled_150']])
    out=[]
    for name,key in [('F_without_legacy30','old30_related'),('F_without_legacy400','old400_related')]:
        allowed={x['episode'] for x in used if not x[key]}
        assert allowed
        for v,items in panels.items():
            for ex in ('both','asena','streamvln'):
                rows=[x for x in items.values() if x['episode'] in allowed and ex in ('both',x['expert'])]
                assert len(rows)==len(allowed)*(2 if ex=='both' else 1)
                out.append(summary(name,v,ex,rows,reference))
    write(HERE/'sensitivity_F.csv',out)
    for x in out:
        if x['version'] in ('v106','M9','M12','M13','M14','M19') and x['expert']=='both':
            print(*[x[k] for k in ('group','version','trajectories','hits','failures','alerts','sr_n','mean_spl')])


if __name__=='__main__':
    if sys.argv[1:]==['--plan']:
        p=protocol()
        if not LOCK.exists():once(LOCK,dict(created=now(),**p))
        assert all(read(LOCK)[k]==v for k,v in p.items())
        print(p['scheduled_150'])
    else:evaluate()
