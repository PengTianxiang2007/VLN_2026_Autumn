"""Offline-only aggregation. No labels passed to policies."""
import csv,statistics
from plan import HERE,read,OUT
from inputs import sp,examples,alarms,windows
from collections import Counter

def save_csv(path,records):
    p=path.with_suffix('.tmp')
    with p.open('w',newline='') as f:
        writer=csv.DictWriter(f,list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    p.replace(path)

def labels(group):
    if group=='dev':
        return {r['backbone']+'-'+r['episode_id']:r for r in sp.rows(sp.D.parent/sp.REF/'paired.csv') if r['seed']=='100'}
    if group=='final':return {r['key']:r for r in read(OUT/'reference.json')}
    return {r['case']:dict(r,scene=r['scene_id']) for r in sp.rows(sp.TEST)}

def loaded(group,jobs=(),previous=True):
    items,_,prior=examples(group)
    scores=labels(group)
    records=[]
    for k,c in items.items():
        r=scores[k]
        extra={job:read(OUT/job/group/(k+'.json'))['evidence'] for job in jobs}
        if previous:
            x=read(prior/(k+'.json'))
            assert x['key']==k
            history=x['windows']
            assert [(w['start'],w['end'],w['stop']) for w in history]==list(windows(c['actions']))
        else:history=[dict(start=s,end=t,stop=b) for s,t,b in windows(c['actions'])]
        info=dict(group=group,key=k,scene=r['scene'],episode=str(r['episode_id']),success=int(r['success']),spl=float(r['spl']))
        records.append((info,history,c,extra))
    assert len({i['key'] for i,*_ in records})==len(records)
    return records

def describe(info,history,levels):
    assert len(levels)==len(history)
    hits=[i for i,v in enumerate(levels) if v]
    return dict(info,alarm=int(bool(hits)),early=int(bool(hits and not history[hits[0]]['stop'])),
                first=history[hits[0]]['end'] if hits else '',stop=int(history[-1]['stop']))

def summary(rows):
    fail=[r for r in rows if not r['success']]
    good=[r for r in rows if r['success']]
    m=len(fail);n=len(good)
    f,s=[sum(r['alarm'] for r in g) for g in [fail,good]]
    ef,es=[sum(r['early'] for r in g) for g in [fail,good]]
    return dict(n=m+n,fail=m,hit=f,recall=round(f/m,5) if m else None,success=n,alert=s,rate=round(s/n,5) if n else None,
                early_hit=ef,early_alert=es,precision=round(f/(s+f),5) if s+f else None,
                sr=round(n/(m+n),5),spl=round(statistics.mean(r['spl'] for r in rows),5))

def baseline(history,version):
    strong=0
    segment=0
    previous=0
    prev_risk=0
    for w,a in zip(history,alarms(history,58)):
        if 'segment' in w:
            segment=segment+1 if w['segment']['verdict']=='OFF_ROUTE' else 0
        if version=='v58':yield a==2
        elif w['stop']:
            support=(w['read']['stop']=='elsewhere' and w['endpoint']['position'] in ('outside','wrong_place')
                     or w.get('neighborhood',{}).get('assessment') in ('substantial','incompatible')
                     or prev_risk or segment>=2)
            yield a==2 and (support if version=='v59' else previous>0 or segment>=2)
        else:
            strong=strong+1 if a==2 else 0
            yield strong>=2 and (segment>=2 or w['initial']+previous>=3) if version=='v59' else strong>=3
        previous=w['initial']
        prev_risk=a
if __name__=='__main__':
    out=[]
    for g in ('dev','a','b'):
        records=loaded(g)
        for v in ('v58','v59','v60'):
            r=[describe(i,h,list(baseline(h,v))) for i,h,c,e in records]
            out.append(dict(group=g,version=v,**summary(r)))
            print(g,v,*summary(r).values())
    save_csv(HERE/'initial.csv',out)
