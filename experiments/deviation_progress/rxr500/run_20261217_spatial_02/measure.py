"""Freeze each complete prediction table, then join the native paired outcomes."""
from collections import Counter,defaultdict
from statistics import mean,median
from pathlib import Path
import csv,json,sys
from lock_panel import check,cohort,LOCK,HERE
from panel import ALL,PRIMARY
from decisions import apply
from review_open import merge
from context_queries import stream,read,sources
from analysis_io import save

OUT=cohort.OUT
EXPERTS=('asena','streamvln','both')


def choice(episode,expert,key,version,g,cost,policies=ALL,judge=apply):
    p=policies.get(version)
    first=None
    early=False
    wide=False
    weak_early=False
    info=[]
    reason=''
    calls=0
    extra=0.
    seen=[]
    for r in episode:
        if p is None:
            d=dict(alarm=r['alarm'],wide=r['wide'],queried=False,reason='v106')
        else:d=judge(r,expert,p)
        if d['queried']:
            calls+=r['attempts']
            extra+=r['probe_s']
            seen.append(r['t'])
        if d['alarm']:
            if first is None:
                first=r['t']
                reason=d['reason']
            early|=not r['stop']
        wide|=d['wide']
        weak_early|=d['wide'] and not r['stop']
        if d['alarm'] or d['queried']:info.append([r['t'],d['reason'],int(d['queried'])])
    assert len(seen)<=3
    return dict(group=g,version=version,key=key,expert=expert,first=first,reason=reason,
                alarm=int(first is not None),early=int(early),wide=int(wide),wide_early=int(weak_early),
                extra=calls,requests=cost['requests']+calls,probe_s=round(extra,4),
                service_s=round(cost['seconds']+extra,4),checks='/'.join(map(str,seen)))


def bills(g):
    if g=='F':return None
    with (cohort.PILOT/'cases.csv').open() as f:
        return {(r['key'],r['version']):dict(requests=int(r['requests']),seconds=float(r['service_s']))
                for r in csv.DictReader(f) if r['group']==g and r['version'] in ('v106','local')}


def predictions(g,include_queries=True,policies=ALL,judge=apply):
    costs=bills(g)
    selected={k:p for k,p in policies.items() if not p.arm or include_queries}
    out=[]
    for k,c,m,rows in stream(g):
        if g=='F':
            record=read(OUT/'traces'/(k+'.json'))
            original=record['original']
            full,local=record['cost']['full'],record['cost']['local']
        else:
            original=read(sources.DEST/'traces'/g/(k+'.json'))['records']
            full,local=costs[k,'v106'],costs[k,'local']
        ex=sources.expert(k)
        base=choice(original,ex,k,'v106',g,full)
        entries=[base]
        for arm in ('graph','even'):
            if arm=='even' and not include_queries:continue
            seq=merge(g,k,c,m,rows,arm if include_queries or g=='open' else 'no_query')
            for v,p in selected.items():
                if (p.arm or 'graph')!=arm:continue
                entries.append(choice(seq,ex,k,v,g,local,policies,judge))
        assert len(entries)==1+len(selected)
        for r in entries:
            r['parent']=base['first']
            r['parent_early']=base['early']
            r['with_five']=int(r['early'] and c['actions'][r['first']:].count(1)>=5)
        out.extend(entries)
    n=200 if g=='open' else 300
    assert len(out)==n*(len(selected)+1)
    return out


def attach(g,rows):
    if g=='F':
        sealed=read(HERE/'paired_sealed.json')
        assert sealed['plan']==cohort.sha(cohort.PLAN)
        assert len(sealed['front'])==len(sealed['truth'])==300
        truth={}
        for k,h in sealed['truth'].items():
            path=OUT/'scores'/(k+'.json')
            assert cohort.sha(path)==h
            assert cohort.sha(OUT/'rgb'/(k+'.json'))==sealed['front'][k]
            x=read(path)
            assert x['key']==k and x['seed']==100
            truth[k]=dict(expert=x['expert'],scene=x['scene'],episode=x['episode_id'],
                          success=int(x['success']),spl=float(x['spl']))
        assert Counter(x['episode'] for x in truth.values()).most_common()[0][1]==2
        assert len({x['episode'] for x in truth.values()})==150
        for i in range(1,151):
            assert truth[f'A{i:03}']['episode']==truth[f'S{i:03}']['episode']
    else:
        from analysis_io import labels
        truth=labels(g)
    assert set(truth)=={r['key'] for r in rows}
    for r in rows:
        native=truth[r['key']]
        assert native['expert']==r['expert']
        if g!='F':
            assert r['parent']==(int(native['first']) if native['first'] else None)
            assert r['parent_early']==int(native['early'])
        r.update(scene=native['scene'],episode=str(native['episode']),success=int(native['success']),
                 spl=float(native['spl']),seed=100)
    return rows


def metric(s):
    failed=[r for r in s if not r['success']]
    ok=[r for r in s if r['success']]
    hits=lambda items,k:sum(r[k] for r in items)
    fh=hits(failed,'alarm')
    sa=hits(ok,'alarm')
    paired=Counter((r['success'],r['alarm']) for r in s if bool(r['alarm'])!=(r['parent'] is not None))
    pct=lambda n,d:round(n/d*100,3) if d else None
    return dict(n=len(s),success=len(ok),fail=len(failed),sr_pct=pct(len(ok),len(s)),
             mean_spl=round(mean(r['spl'] for r in s),6),hit=fh,alert=sa,
             recall_pct=pct(fh,len(failed)),alert_pct=pct(sa,len(ok)),passes=int(sa*5<len(ok)),
             early_hit=hits(failed,'early'),early_alert=hits(ok,'early'),
             early_recall_pct=pct(hits(failed,'early'),len(failed)),
             early_alert_pct=pct(hits(ok,'early'),len(ok)),early_five=hits(failed,'with_five'),
             wide_hit=hits(failed,'wide'),wide_alert=hits(ok,'wide'),
             wide_recall_pct=pct(hits(failed,'wide'),len(failed)),
             wide_alert_pct=pct(hits(ok,'wide'),len(ok)),
             wide_early_hit=hits(failed,'wide_early'),wide_early_alert=hits(ok,'wide_early'),
             flagged_failure_pct=pct(fh,fh+sa),
             gained=paired[0,1],lost=paired[0,0],added=paired[1,1],removed=paired[1,0],
             extra=hits(s,'extra'),calls=round(mean(r['requests'] for r in s),4),
             seconds=round(mean(r['service_s'] for r in s),3),
             median_seconds=round(median(r['service_s'] for r in s),3))


def table(rows,policies=ALL):
    data=[]
    for g in dict.fromkeys(x['group'] for x in rows):
        subset=[x for x in rows if x['group']==g]
        for name in ['v106',*policies]:
            a=[x for x in subset if x['version']==name]
            if not a:continue
            for expert in EXPERTS:
                items=[x for x in a if expert=='both' or x['expert']==expert]
                data.append(dict(group=g,version=name,expert=expert,**metric(items)))
    return data


def seal(g,complete=True):
    check()
    assert g in ('open','D','E','F')
    if g=='F' and not complete:raise ValueError('No partial test scoring')
    out=predictions(g,complete)
    kind=g if complete else 'unqueried_'+g
    path=OUT/f'blind_{kind}.csv'
    if not path.exists():save(path,out)
    else:
        with path.open() as f:
            assert list(csv.DictReader(f))==[{k:'' if v is None else str(v) for k,v in r.items()} for r in out]
    lock=dict(group=kind,predictions=cohort.sha(path),lock=cohort.sha(LOCK))
    seal=OUT/f'predictions_{kind}.json'
    if not seal.exists():cohort.once(seal,dict(lock,at=cohort.now()))
    assert all(read(seal)[k]==v for k,v in lock.items())
    if g=='F':
        final=HERE/'evaluation.json'
        if not final.exists():cohort.once(final,dict(read(seal),sample=cohort.sha(HERE/'paired_sealed.json')))
        assert read(final)['predictions']==cohort.sha(path)
    return out


def grade(g,out,complete=True):
    kind=g if complete else 'unqueried_'+g
    joined=attach(g,out)
    stats=table(joined)
    dest=HERE if complete else OUT
    save(dest/f'metrics_{kind}.csv',stats)
    save(dest/f'cases_{kind}.csv',joined)
    for x in stats:
        if x['expert']=='both' or x['version'] in ('v106',PRIMARY):
            print(*(x[q] for q in ['group','version','expert','hit','fail','alert','success','early_hit',
                  'early_alert','extra','calls','seconds']),flush=True)

def report(g,complete=True):
    if g=='F' and (HERE/'extra_lock.json').exists():
        raise RuntimeError('Use support_report.py F to seal both panels before scoring')
    grade(g,seal(g,complete),complete)


if __name__=='__main__':
    for group in sys.argv[1:]:
        report(group.lstrip('~'),not group.startswith('~'))
