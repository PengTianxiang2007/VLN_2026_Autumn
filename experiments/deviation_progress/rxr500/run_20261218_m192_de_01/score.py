"""Score the complete run, offline. Detection never imports this file."""
from run import *
import csv
from collections import Counter,defaultdict
from statistics import mean,median
from math import isclose
import importlib.util
sys.path.insert(0,str(BASE))
spec=importlib.util.spec_from_file_location('m192_reference',BASE/'report.py')
reference=importlib.util.module_from_spec(spec)
spec.loader.exec_module(reference)

def read(path):
    with path.open() as h:return list(csv.DictReader(h))
def save(path,rows):
    with path.open('x',newline='') as h:
        w=csv.DictWriter(h,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def collect():
    check('M192')
    assert json.loads((BASE.parents[1]/'current_best.json').read_text())['lock_sha256']==sha(LOCK)
    tasks=panel()
    assert getrows()==list(map(list,summary(tasks)))
    assert len(list((OUT/'formal').glob('*/result.json')))==len(tasks)==600
    assert (OUT/'M192_recheck').resolve()==(OUT/'formal').resolve()
    # Bind the original scoring functions to this run. No recomputation of alarms.
    reference.OUT=OUT
    reference.panel=lambda phase:tasks
    rows=reference.extract('recheck','M192')
    assert sum(r['calls'] for r in rows)==sum(r['live'] for r in rows)
    assert sum(r['transit']+r['stop']for r in rows)==4589
    assert sum(r['stop']for r in rows)==569
    snapshots=[]
    for r in rows:
        prefix=r['group']+'_'+r['key']
        base=OUT/'formal'/prefix
        result=json.loads((base/'result.json').read_text())
        ts=result['memory']['temporal']
        assert len(ts)==r['stop']+r['transit']
        assert bool(r['alarm'])==bool(r['early'] or r['terminal'])
        assert result['first']==next((x for x in ts if x['alarm']),None)
        assert all(x['alarm']==(x['verdict']=='off' and (x['stop'] or bool(i and ts[i-1]['verdict']=='off'))) for i,x in enumerate(ts))
        assert all(x['proof']==[] or max(x['proof'])<=x['end'] for x in ts)
        for i,x in enumerate(ts):
            snapshots.append(dict(group=r['group'],key=r['key'],expert=r['expert'],index=i+1,
                 start=x['start'],end=x['end'],stop=int(x['stop']),verdict=x['verdict'],alarm=int(x['alarm']),
                 reason=x['reason'] or '',evidence=x['evidence'],proof=' '.join(map(str,x['proof'])),
                 fork_updates=len(x['forks']),requests=x.get('requests',1),errors=' '.join(x['errors'])))
        r.update(first_stop_only=int(r['alarm'] and not r['early']),checkpoints=len(ts),
                 off_without_alarm=sum(x['verdict']=='off' and not x['alarm'] for x in ts),
                 alarm_events=sum(x['alarm'] for x in ts),stage=result['memory']['progress'].get('arrival',{}).get('stage',''),
                 retries=len(list(base.glob('*.err'))))
    reference.save(OUT/'blind.csv',rows)
    reference.save(OUT/'checkpoints.csv',snapshots)
    digest=sha(OUT/'blind.csv')
    locked=dict(locked_at=now(),model='M192',lock_sha256=sha(LOCK),tasks_sha256=sha(OUT/'tasks.json'),
                observations=len(rows),checkpoints=len(snapshots),blind_sha256=digest,
                frames_sha256=sha(OUT/'checkpoints.csv'),inputs={x.name:sha(x) for x in HERE.glob('*.py')})
    (OUT/'record.json').write_text(json.dumps(locked,ensure_ascii=False,indent=2))
    print('sealed',digest,len(snapshots),'reviews',flush=True)
    return rows

def getrows():return json.loads((OUT/'tasks.json').read_text())

def attach(rows):
    # Only use the archived expert's original SR / SPL and IDs. All variants share them.
    labels={}
    for g in 'DE':
        for l in read(sources.LABELS[g]):
            key=(g,l['key'])
            observed=(l['expert'],l['episode'],l['scene'],int(l['success']),float(l['spl']))
            if key in labels:assert labels[key]==observed
            labels[key]=observed
    assert len(labels)==600
    meta={(x['group'],x['episode']):x for x in read(HERE/'routes.csv') if x['group']in ('D','E')}
    archived={(l['group'],l['key']):l for l in read(OUT.with_name('run_20261217_flow_01')/'pairs.csv')
              if l['mode']=='diff' and l['group'] in ('D','E')}
    assert len(archived)==len(rows)==len(labels)
    for r,(g,k,c) in zip(rows,panel()):
        assert (r['group'],r['key'])==(g,k)
        expert,ep,scene,success,spl=labels[g,k]
        assert r['expert']==expert and Path(c['capture']).parts[-2 if k[0]=='A' else -3]==ep
        u=meta[g,ep]; other=archived[g,k]
        assert other['expert']==expert and other['episode']==ep and other['scene']==scene==u['scene']
        assert int(other['success'])==success and isclose(float(other['spl']),spl,abs_tol=1e-6)
        r.update(episode=ep,scene=scene,language=u['language'],success=success,spl=spl,
                 path_repeat=u['path_matches'],endpoint_repeat=u['ends_matches'])
    assert len({(r['expert'],r['episode']) for r in rows})==600
    reference.save(HERE/'M192_DE_cases.csv',rows)
    return rows

def fraction(num,den):return round(num/den,6) if den else ''
def metric(group,expert,b):
    d=reference.aggregate(b)
    fail,succ=d['fail'],d['success']
    d.update(group=group,expert=expert,version='M192',sr=fraction(succ,len(b)),tasks=len(set(x['episode']for x in b)),
             detection=fraction(d['alarm_fail'],fail),success_alarm=fraction(d['alarm_success'],succ),
             early_detection=fraction(d['early_fail'],fail),early_success_alarm=fraction(d['early_success'],succ),
             stop_first_fail=d['alarm_fail']-d['early_fail'],stop_first_success=d['alarm_success']-d['early_success'],
             alarm_precision=fraction(d['alarm_fail'],d['alarm_fail']+d['alarm_success']),
             mean_calls=round(d['calls']/len(b),3),mean_s=round(d['seconds']/len(b),3),
             median_s=round(median(x['seconds'] for x in b),3))
    for x in ('checkpoints','off_without_alarm','alarm_events','retries'):
        d[x]=sum(r[x]for r in b)
    return d

def aggregate(rows):
    groups=[]
    for g in ('D','E','D+E','unique_path','unique_endpoints'):
        for e in ('asena','streamvln','all'):
            def take(r):
                if e!='all' and r['expert']!=e:return False
                if g=='unique_path':return not r['path_repeat']
                if g=='unique_endpoints':return not r['endpoint_repeat']
                return g=='D+E' or r['group']==g
            sub=list(filter(take,rows))
            m=metric(g,e,sub);groups.append(m)
            print(g,e,m['n'],m['success'],m['spl'],'alarms',m['alarm_fail'],m['alarm_success'],'transit',m['early_fail'],m['early_success'])
    reference.save(HERE/'M192_DE_metrics.csv',groups)
    return groups
if __name__=='__main__':
    results=collect()
    aggregate(attach(results))

