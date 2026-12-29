"""Validate the paired, frozen cohort, then join scores, geometry and first alarms."""
from prepare import HERE,OUT,INDEX,catalog
from statistics import mean,median
import json,csv,hashlib
from concurrent.futures import ThreadPoolExecutor

TAU=(2.71,3.00,3.33,3.71,4.37) # MOON, released RxR thresholds
DETECTORS=['qwen','qwen_preterminal','qwen_online','moon','mia','mia_shared']
THRESHOLDS=[f'moon_{t:.2f}' for t in TAU]

def save(name,rows):
    with (HERE/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def med(arr):
    return median(arr) if arr else None

def summarize(rows,name):
    alarm=[r for r in rows if r[name]!=None]
    over=[r for r in rows if r['onset']!=None]
    hit=[r for r in alarm if r['onset']!=None]
    offsets=[r[name]-r['onset'] for r in hit]
    shared=[r for r in alarm if r['qwen']!=None]
    return dict(detector=name,total=len(rows),alarms=len(alarm),
                failures=sum(r['success']==0 for r in rows),failure_alarms=sum(r['success']==0 for r in alarm),
                successes=sum(r['success']==1 for r in rows),success_alarms=sum(r['success']==1 for r in alarm),
                unscored=sum(r['success']==None for r in rows),unscored_alarms=sum(r['success']==None for r in alarm),
                ever_over_2m=len(over),alarms_in_over_2m=len(hit),at_over_2m=sum(r[name+'_m']>2 for r in hit),
                before_onset=sum(v<0 for v in offsets),after_return=sum(r[name]>=r['onset'] and r[name+'_m']<=2 for r in hit),
                never_over_2m=len(rows)-len(over),alarms_never_over_2m=len(alarm)-len(hit),
                signed_median=med(offsets),nonnegative_median=med([v for v in offsets if v>=0]),
                lead_median=med([-v for v in offsets if v<0]),both_qwen=len(shared),
                median_steps_vs_qwen=med([r[name]-r['qwen'] for r in shared]))

def main():
    rows=[]
    scores=json.loads((INDEX/'summary500.json').read_bytes())
    qwen={r['episode_id']:r for r in scores['episodes']}
    cases=json.loads((OUT/'cases.json').read_bytes())
    distances=json.loads((OUT/'distances.json').read_bytes())
    first=lambda records:next(iter(records),None)
    assert len(qwen)==len(cases)==len(distances)==500
    # Overlap reads of the 1,000 small result files on the shared volume.
    def prediction(key):
        det,k=key
        return key,json.loads((OUT/det/(k+'.json')).read_bytes())
    with ThreadPoolExecutor(8) as pool:
        predictions=dict(pool.map(prediction,((det,c['key']) for c in cases for det in ('moon','mia'))))
    part=None
    for entry,c in zip(catalog(),cases):
        key=c['key']
        eid=c['episode_id']
        if part!=c['part']:
            part=c['part']
            idx=json.loads((OUT/'index'/(part+'.json')).read_bytes())
        v=idx[key]
        d=distances[key]
        assert len(d)==int(entry['frames'])==len(c['actions'])+1 and None not in d
        assert entry['case']==key and entry['episode_id']==eid
        digest=c.pop('digest')
        assert hashlib.sha256(json.dumps(c,sort_keys=True).encode()).hexdigest()==digest
        q=qwen[eid]
        a=v['alarm'] or {}
        assert all(a.get(k)==(q['first_alarm'] or {}).get(k) for k in ('A','B','robot_frame'))
        row=dict(case=key,episode_id=eid,scene_id=v['episode']['scene_id'],trajectory_id=v['episode']['trajectory_id'],
                 language=v['episode']['language'],steps=len(c['actions']),success=q['success'],spl=q['spl'],
                 onset=first(i for i,x in enumerate(d) if x>2),max_distance_m=max(d),
                 qwen_node=a.get('B'),qwen=a.get('window_end'),qwen_online=a.get('robot_frame'))
        row['qwen_preterminal']=row['qwen'] if row['qwen_node']!=row['steps'] else None
        for det in ('moon','mia'):
            obj=predictions.pop((det,key))
            assert obj['input_sha256']==digest and obj['key']==key and obj['model']==det
            rec=obj['records']
            expected=[t for t,p in c['plans'] if det=='mia' or 0 not in p]
            assert [r['t'] for r in rec]==expected
            assert all(0<=min(r['frames']) and max(r['frames'])==r['frames'][-1]==r['t'] for r in rec)
            row[det]=first(r['t'] for r in rec if r['alarm'])
            assert row[det]==obj['first']
            row[det+'_queries']=len(rec)
            if det=='moon':
                for name,tau in zip(THRESHOLDS,TAU):
                    row[name]=first(r['t'] for r in rec if r['risk']>tau)
                assert row['moon_3.33']==row['moon']
                row['moon_peak']=max((r['risk'] for r in rec),default=None)
            else:
                row['mia_shared']=first(r['t'] for r in rec if r['alarm'] and not r['stop_plan'])
                row['mia_fallback']=sum(not r['answer_tag'] for r in rec)
                row['mia_truncated']=sum(r['finish']=='length' for r in rec)
        for name in DETECTORS+THRESHOLDS:
            t=row[name]
            row[name+'_m']=d[t] if t!=None else None
            if name in DETECTORS:row[name+'_delta_steps']=t-row['onset'] if t!=None and row['onset']!=None else None
        rows.append(row)
    assert len(rows)==len({r['case'] for r in rows})==len({r['episode_id'] for r in rows})==500
    summary=[summarize(rows,d) for d in DETECTORS]
    assert [summary[0][k] for k in ('failure_alarms','success_alarms','unscored_alarms')]==[79,47,6]
    scored=[r for r in rows if r['success']!=None]
    assert len(scored)==486 and sum(r['success'] for r in scored)==279
    print('baseline',len(scored),mean(r['success'] for r in scored),mean(r['spl'] for r in scored))
    print('totals',{k:sum(r[k] for r in rows) for k in ('moon_queries','mia_queries','mia_fallback','mia_truncated')})
    save('paired.csv',rows)
    save('summary.csv',summary)
    save('moon_thresholds.csv',[summarize(rows,d) for d in THRESHOLDS])
    save('scored_only.csv',[summarize(scored,d) for d in DETECTORS])
    for row in summary:print(row)

if __name__=='__main__':main()
