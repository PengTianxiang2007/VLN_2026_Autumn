"""Joint alarm and cost accounting. No alternate inference after consulting labels."""
from bridge import OUT,cohort,sources,HERE,PARENT
import csv,sys,json,hashlib
from index_views import episodes
from compare_views import question,Gate
from select_policy import apply,PANEL,Policy
import measure
from analysis_io import save


def decisions(g,arm,names):
    profiles={'M13':Policy(),**{name:PANEL[name] for name in names}}
    costs=measure.bills(g)
    out=[]
    for k,c,m,seq in episodes(g):
        expert=sources.expert(k)
        gate=Gate()
        if g=='F':
            blob=cohort.read(cohort.OUT/'traces'/(k+'.json'))
            original=blob['original']
            full,local=blob['cost']['full'],blob['cost']['local']
        else:
            original=cohort.read(sources.DEST/'traces'/g/(k+'.json'))['records']
            full,local=costs[k,'v106'],costs[k,'local']
        base=measure.choice(original,expert,k,'v106',g,full)
        for r in seq:
            t=r['t']
            enabled=gate.due(r,expert)
            r.update(available=enabled,margin=None,probe_s=0,attempts=0)
            path=OUT/'reviews'/g/arm/f'{k}-{t}.json'
            if enabled and path.exists():
                answer=cohort.read(path)
                q=question(r,c['instruction'],m['frames'][:t+1],c['actions'][:t],arm)
                if q['digest']!=answer['digest']:raise ValueError('Request mismatch')
                r.update(margin=answer['margin'],probe_s=answer['seconds'],attempts=answer['attempts'])
        entries=[base]+[measure.choice(seq,expert,k,v,g,local,profiles,apply) for v in profiles]
        for x in entries:
            x.update(parent=base['first'],parent_early=base['early'],
                     with_five=int(x['early'] and c['actions'][x['first']:].count(1)>=5),arm=arm)
            if x['version'] in names and arm=='even':x['version']+='_even'
        out.extend(entries if arm=='timeline' else entries[2:])
    expected=200 if g=='open' else 300
    assert len(out)==expected*(len(names)+(2 if arm=='timeline' else 0))
    return out


def stats(rows):
    versions=dict.fromkeys(r['version'] for r in rows if r['version']!='v106')
    return measure.table(rows,policies=versions)


def describe(rows):
    for x in rows:
        if x['expert']=='both':
            print(*(x[k] for k in ('group','version','hit','fail','alert','success','early_hit',
                                     'early_alert','extra','calls','seconds')),flush=True)


def test(g,arms=('timeline','even')):
    if g=='open':
        names=list(PANEL)
    else:
        from choose import finalists,verify
        verify()
        names=finalists()
        assert names and set(arms)=={'timeline','even'}
    out=[r for arm in arms for r in decisions(g,arm,names)]
    kind=g if len(arms)==2 else g+'_'+arms[0]
    path=OUT/f'blind_{kind}.csv'
    if not path.exists():save(path,out)
    else:
        with path.open() as file:
            assert list(csv.DictReader(file))==[{k:'' if v is None else str(v) for k,v in r.items()} for r in out]
    if g=='F':
        lock=dict(at=cohort.now(),blind=cohort.sha(path),sample=cohort.sha(PARENT/'paired_sealed.json'),
                  policy=cohort.sha(HERE/'locked.json'))
        seal=HERE/'predictions_F.json'
        if not seal.exists():cohort.once(seal,lock)
        assert all(cohort.read(seal)[k]==v for k,v in lock.items() if k!='at')
        # The other two panels save their blind files before reading any label.
        from support_report import evaluate
        evaluate(g)
    if g=='open':
        # Cross-check the unmodified reference before reading any new result.
        with (PARENT/'support_cases_open.csv').open() as file:
            ref={r['key']:r for r in csv.DictReader(file) if r['version']=='M13'}
        for r in out:
            if r['version']=='M13':
                assert all(str(r[k])==ref[r['key']][k] for k in ('alarm','early','wide','reason','requests'))
    joined=measure.attach(g,out)
    result=stats(joined)
    dest=HERE if len(arms)==2 else OUT
    save(dest/f'metrics_{kind}.csv',result)
    save(dest/f'cases_{kind}.csv',joined)
    describe(result)


if __name__=='__main__':
    for group in sys.argv[1:]:
        if group=='pilot':test('open',('timeline',))
        elif group in ('open','D','E','F'):test(group)
        else:raise ValueError(group)
