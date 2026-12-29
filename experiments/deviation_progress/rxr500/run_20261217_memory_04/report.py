"""Score complete, sealed recording groups. These rows never feed the detector."""
import json,csv,sys
from collections import Counter
from statistics import mean,median
from cohort_night import OUT,HERE,ROOT,panel,simple,sources
from trials import folder
from cadence import schedule
from replay_simple import replay
from assess_memory import predict

def read(path):
    with path.open() as f:return list(csv.DictReader(f))

def save(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader();w.writerows(rows)

def entries(phase,version,g,k,c):
    old=phase in ('dev','screen')
    if version=='M13-simple' and phase not in ('confirm','heldF'):
        rows=replay(sources.DATA[g],k,c)
        m=None
        tokens=len(rows)
        seconds=0
        live=0
    elif version=='M16' and old:
        rows,m,tokens=predict(phase=='dev',g,k,c,'M16')
        seconds=0
        live=0
    else:
        p=OUT/(version+'_'+phase)/(g+'_'+k)
        r=json.loads((p/'result.json').read_text())
        assert r['version']==version and r['expert']==sources.expert(k)
        m=r['memory']
        rows=m['temporal']
        logs=[json.loads(l) for l in (p/'requests.jsonl').read_text().splitlines()]
        assert len(logs)==len(rows)
        requests=[part for x in logs for part in x.get('parts',[x])]
        tokens=sum(x['usage']['completion_tokens'] if 'usage' in x else 1 for x in requests)
        live=sum('cached' not in x for x in requests)
        seconds=sum(x['seconds'] for x in requests if 'cached' not in x)
        for row,l in zip(rows,logs):
            assert row['views']==l.get('frames',l.get('ids'))
            parts=l.get('parts',[l])
            assert row.get('requests',1)==len(parts) and parts
            assert len(parts)==1 or row['stop']
            for x in parts:
                ids=x.get('frames',x.get('ids'))
                assert 0<=min(ids) and ids[-1]==row['end'] and len(ids)<=8
        if version=='M13-simple':m=None
    actions=c['actions']
    assert [(r['start'],r['end'],r['stop']) for r in rows]==list(schedule(version,actions))
    assert all(0<=min(r['views']) and r['views'][-1]==r['end'] and len(r['views'])<=8 for r in rows)
    if m:
        p=m['progress']
        assert ' '.join(p['goals']).split()==c['instruction'].split()
        assert all(not f['choice'] or (f['via']>f['at'] and 1 in actions[f['at']:f['via']]) for f in m['spatial'])
    return rows,m,tokens,live,seconds

def extract(phase,version):
    tasks=panel(phase)
    if phase.startswith('held'):assert (OUT/'heldF_sealed.json').exists()
    result=[]
    for g,k,c in tasks:
        rows,m,tokens,live,seconds=entries(phase,version,g,k,c)
        first=next((r['end'] for r in rows if r['alarm']),'')
        t=rows[:-1] if rows[-1]['stop'] else rows
        forks=m['spatial'] if m else []
        result.append(dict(phase=phase,group=g,key=k,expert=sources.expert(k),version=version,
            calls=sum(z.get('requests',1) for z in rows),tokens=tokens,live=live,seconds=round(seconds,4),actions=len(c['actions'])-int(c['actions'][-1]==0),
            first=first,alarm=int(first!=''),early=int(any(r['alarm'] for r in t)),stop=int(rows[-1]['stop']),
            terminal=int(rows[-1]['alarm'] and rows[-1]['stop']),transit=len(t),
            conflict=sum(r.get('verdict')=='off' or r.get('conflict',False) for r in t),
            forks=len(forks),choices=sum(bool(x['choice']) for x in forks),
            goals=len(m['progress']['goals']) if m else 0,proof=len(m['progress']['proof']) if m else 0,
            revisions=sum(len(y['proof'])<len(x['proof']) for x,y in zip(t,t[1:])) if m else 0,
            errors=sum(len(r.get('errors',[])) for r in rows)))
    return result

def score(phase,v):
    if phase.startswith('held'):
        seal=json.loads((OUT/'heldF_sealed.json').read_text())
        assert v in seal['data']
    cache=OUT/(phase+'_'+v+'_scored.csv')
    if cache.exists():
        rows=read(cache)
        for r in rows:
            for n in list(r):
                if n in ('seconds','spl'):r[n]=float(r[n])
                elif n not in ('phase','group','key','expert','version','scene','episode','first'):r[n]=int(r[n])
                elif n=='first' and r[n]!='':r[n]=int(r[n])
        return rows
    rows=extract(phase,v)
    save(OUT/(phase+'_'+v+'_blind.csv'),rows)
    parts=('dev','screen','larger') if phase=='confirm' else (phase,)
    meta={(r['group'],r['route']):r for r in read(HERE/'route_metadata.csv') if r['phase'] in parts}
    keys={(x['group'],x['key']) for x in rows}
    labels={(r['group'],r['key']):r for r in read(OUT.with_name('run_20261217_flow_01')/'pairs.csv')
            if r['mode']=='diff' and (r['group'],r['key']) in keys}
    for x in rows:
        g=x['group'];k=x['key']
        t=labels[g,k];u=meta[g,k.split('-')[-1] if g=='open' else k[1:]]
        assert t['expert']==x['expert'] and (t['episode'],t['scene'])==(u['episode'],u['scene']), (t['episode'],u)
        x.update(scene=t['scene'],episode=t['episode'],success=int(t['success']),spl=float(t['spl']),
                 duplicate_endpoint=int(u['duplicate_endpoint']))
    assert len({(x['group'],x['episode'],x['expert']) for x in rows})==len(rows)
    save(cache,rows)
    return rows

def aggregate(rows):
    r=dict(n=len(rows),spl=round(mean(x['spl'] for x in rows),6))
    for s,kind in enumerate(('fail','success')):
        a=[x for x in rows if x['success']==s]
        r[kind]=len(a)
        for key in ['alarm','early','terminal','stop']:
            r[key+'_'+kind]=sum(x[key] for x in a)
    for n in ['calls','tokens','live','seconds','transit','conflict','forks','choices','goals','proof','revisions','errors']:
        r[n]=round(sum(x[n] for x in rows),5)
    return r

def table(by_version):
    groups=sorted({r['group'] for r in next(iter(by_version.values()))})
    for g in ['all']+(groups if len(groups)>1 else []):
        for exp in ['all','asena','streamvln']:
            for v,rows in by_version.items():
                b=[x for x in rows if (g=='all' or g==x['group']) and exp in ('all',x['expert'])]
                yield dict(group=g,expert=exp,version=v,**aggregate(b))

def report(phases,versions,name):
    by_version={v:[r for p in phases for r in score(p,v)] for v in versions}
    match=lambda a:[(r['group'],r['key'],r['success'],r['spl']) for r in a]
    assert all(match(b)==match(next(iter(by_version.values()))) for b in by_version.values())
    results=list(table(by_version))
    save(HERE/(name+'_summary.csv'),results)
    for x in results:
        if x['group']=='all' and x['expert']=='all':
            print(x['version'],x['n'],'SR',x['success'],'SPL',x['spl'],'detected',x['alarm_fail'],'/',x['fail'],
                  'alert',x['alarm_success'],'/',x['success'],'early',x['early_fail'],x['early_success'],
                  'tok',x['tokens'],'fork',x['forks'],x['choices'],'rev',x['revisions'],'err',x['errors'])
    return by_version
if __name__=='__main__':
    args=sys.argv[1:]
    report(args[0].split('+'),args[1:],args[0].replace('+','_'))
