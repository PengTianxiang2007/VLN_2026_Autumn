"""External validity of the policies already sealed for #43, using the two cutoffs in #50.

Descriptive only. The two headings give two outcomes per task and no independent
unit of replication. We never reselect a rule or acquire new navigation trials.
"""
import csv
from collections import Counter
import hashlib
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
TEST=BASE/'run_20261226_43_interface_eval'
NATURAL=BASE/'run_20261227_50_natural'
OUT=ROOT/'outputs'/TEST.relative_to(ROOT/'experiments')
sys.path.insert(0,str(BASE))
from paired import table,compact,read,dump,describe

LABELS=('native','original','history','repeat','chosen','fixed_rule','pooled')
POLICIES=('chosen','fixed_rule','pooled')
VIEWS=('arrival','restore')


def load(path):
    with path.open() as f:return list(csv.DictReader(f))


def gains(rows):
    n=len(rows)
    assert n
    scores={k:describe(rows,k) for k in LABELS}
    def exclusive(a,b):return sum(r[a]>r[b] for r in rows)
    a=exclusive('original','history')
    b=exclusive('history','original')
    fixed='original' if a>=b else 'history'
    neither=sum(1-max(r['original'],r['history']) for r in rows)
    gained,lost=exclusive('chosen',fixed),exclusive(fixed,'chosen')
    assert n-neither==scores[fixed]['success']+min(a,b)
    assert scores['chosen']['success']==scores[fixed]['success']+gained-lost
    assert all(all(r[k]==r[r[k+'_arm']] and r[k+'_spl']==r[r[k+'_arm']+'_spl']
                   for k in POLICIES) for r in rows)
    return dict(tasks=len(set((r['eid'],r['seed']) for r in rows)),observations=n,
                scores=scores,sector=Counter(r['sector'] for r in rows),
                choices=Counter(r['chosen_arm'] for r in rows),best_fixed=fixed,
                only_original=a,only_history=b,neither=neither,
                both_success=n-a-b-neither,upper=n-neither,available=min(a,b),gains=gained,losses=lost,
                selected_over_fixed=gained-lost,selected_over_repeat=scores['chosen']['success']-scores['repeat']['success'],
                agreement={k:sum(r['chosen_arm']==r[k+'_arm'] for r in rows) for k in ('fixed_rule','pooled')},
                takeovers=sum(r['takeovers'] for r in rows),moves=sum(r['moves'] for r in rows),
                since_takeover=sum(r['since_takeover'] for r in rows))


def controlled(choices):
    source=load(TEST/'choices.csv')
    assert len(source)==len(choices)==126
    rows=[]
    for r in source:
        key=(r['eid'],r['state'])
        q=choices.pop(key)
        assert r['seed']=='100' and int(r['angle'])==q['angle'] and r['sector']==q['sector']
        row={k:r[k] for k in ('eid','scene','state','sector','src')}
        row.update({k:int(r[k]) for k in ('seed','t','moves','angle','takeovers',*LABELS)})
        row.update({k+'_spl':float(r[k+'_spl']) for k in LABELS})
        for k in POLICIES:
            assert r[k+'_arm']==q[k]
            row[k+'_arm']=q[k]
        row.update(window='pre_turn',since_takeover=float(r['since_takeover']),eligible=1)
        rows.append(row)
    assert not choices
    return rows


def natural(choices):
    old={(q['eid'],q['state']):q for q in load(TEST/'natural.csv')}
    data=load(NATURAL/'paired.csv')
    trials={(q['eid'],q['view'],q['arm']):q for q in load(NATURAL/'arms.csv')}
    assert len(old)==len(choices)==158 and len(data)==79 and len(trials)==790
    rows=[]
    for r in data:
        e=r['eid']
        for v in VIEWS:
            key=e,'arrival' if v=='arrival' else 'correction'
            ref=old[key]
            q=choices.pop(key)
            assert ref['arm']==q['chosen'] and ref['sector']==q['sector']
            assert all(r[k]==ref[k] for k in ('seed','scene','eid','t','b','eligible','native'))
            assert abs(float(r['native_spl'])-float(ref['native_spl']))<1e-7
            assert r['seed']=='100'
            for window in ('H','B'):
                arms={'original':'C','history':window,'repeat':'R'}
                use=trials[e,v,arms[q['chosen']]]
                row=dict(eid=e,scene=r['scene'],state=v,sector=q['sector'],src=r['block'],window=window,
                         angle=q['angle'],takeovers=1,moves=int(use['moves']),since_takeover=float(use['since_takeover']),
                         native=int(r['native']),native_spl=float(r['native_spl']))
                row.update({k:int(r[k]) for k in ('seed','t','b','eligible')})
                assert row['moves']==int(ref['moves']) and row['moves']==int(use['h'])-row['t']
                for label in LABELS[1:]:
                    arm=q[label] if label in POLICIES else label
                    item=trials[e,v,arms[arm]]
                    assert all(item[k]==r[k] for k in ('seed','scene','eid','t','b'))
                    col=v+'_'+arms[arm]
                    row[label]=int(item['success'])
                    row[label+'_spl']=float(item['spl'])
                    assert row[label]==int(r[col]) and row[label+'_spl']==float(r[col+'_spl'])
                    if label in POLICIES:row[label+'_arm']=arm
                rows.append(row)
    assert not choices
    return rows


def main():
    assert all(p.is_file() for p in (TEST/'summary.json',TEST/'natural.json',NATURAL/'summary.json'))
    assert hashlib.sha256((OUT/'choices.json').read_bytes()).hexdigest()==read(OUT/'published.json')['choices']
    locked=read(OUT/'choices.json')
    key=lambda which:{(q['eid'],q['state']):q for q in locked[which]}
    rr=controlled(key('committed'))
    nn=natural(key('secondary'))
    out={}
    def report(name,rows):
        q=out[name]=gains(rows)
        print(name,q['tasks'],q['observations'],compact(q['scores']['chosen']),q['gains'],q['losses'],q['available'])
    for v in ('aligned','side','both'):
        report('controlled_'+v,[r for r in rr if v in ('both',r['state'])])
    for w in ('H','B'):
        for v in (*VIEWS,'both'):
            data=[r for r in nn if r['window']==w and v in ('both',r['state'])]
            for tag,n in [('feasible',79),('returned',47)]:
                kept=[r for r in data if tag=='feasible' or r['eligible']]
                assert len(kept)==n*(1+(v=='both'))
                report('natural_'+w+'_'+v+'_'+tag,kept)
    table(HERE/'window_transfer.csv',rr+nn)
    dump(HERE/'window_transfer.json',out)


if __name__=='__main__':main()
