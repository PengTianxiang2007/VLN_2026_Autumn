"""Join completed detector records to outcomes and offline geometry, never to model inputs."""
import csv
import hashlib
import json
from statistics import mean,median
from prepare import OUT, HERE

# Published R2R cutoffs from MOON's monitor/score.py, fixed independently of this sample.
MOON_TAU=(2.29,2.54,3.08,3.83,4.67)

def write_table(path,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def first(items):
    return next(iter(items),None)

def med(values):
    return median(values) if values else None

def collect():
    data=(OUT/'cases.json').read_bytes()
    sha=hashlib.sha256(data).hexdigest()
    distances=json.loads((OUT/'distances.json').read_bytes())
    rows=[]
    timings=[]
    for r in json.loads(data):
        k=r['key']
        geom=distances[k]
        d=geom['distances']
        assert len(d)==r['steps']+1
        onset=first(i for i,x in enumerate(d) if x>2)
        row={name:r[name] for name in ('backbone','scene','episode_id','seed','steps','success','spl')}
        row.update(first_over_2m=onset,max_distance_m=round(max(d),4),qwen_node=r['qwen_B'],
                   qwen=geom['qwen_window_end'],qwen_before_terminal=geom['qwen_window_end'] if not r['qwen_terminal'] else None)
        assert (row['qwen'] is None)==(row['qwen_node'] is None)
        for name in ('moon','mia'):
            obj=json.loads((OUT/name/(k+'.json')).read_bytes())
            assert obj['key']==k and obj['model']==name and obj['input_sha256']==sha
            records=obj['records']
            expected=[t for t,a in r['plans'] if name=='mia' or 0 not in a]
            assert [v['t'] for v in records]==expected
            assert all(v['frames'][-1]==max(v['frames'])==v['t'] for v in records)
            row[name]=first(v['t'] for v in records if v['alarm'])
            assert obj['first']==row[name]
            if name=='mia':
                row['mia_shared']=first(v['t'] for v in records if not v['stop_plan'] and v['alarm'])
                row['mia_truncated']=sum(v['finish']=='length' for v in records)
                row['mia_fallback']=sum(not v['answer_tag'] for v in records)
            else:
                row['moon_peak']=max((v['risk'] for v in records),default=None)
                for tau in MOON_TAU:
                    field=f'moon_{tau:.2f}'
                    row[field]=first(v['t'] for v in records if v['risk']>tau)
                assert row['moon_2.54']==row['moon']
            timings.append(dict(backbone=r['backbone'],episode_id=r['episode_id'],detector=name,
                                queries=len(records),gpu=obj['device'],seconds=obj['elapsed']))
        for name in ('qwen','qwen_before_terminal','moon','mia','mia_shared',*(f'moon_{tau:.2f}' for tau in MOON_TAU)):
            t=row[name]
            row[name+'_distance_m']=d[t] if t is not None else None
            row[name+'_delta_steps']=t-onset if t is not None and onset is not None else None
        rows.append(row)
    assert len(rows)==len({(r['backbone'],r['episode_id'],r['seed']) for r in rows})==200
    return rows,timings

def summary(rows,name):
    alarms=[r for r in rows if r[name] is not None]
    off=[r for r in rows if r['first_over_2m'] is not None]
    caught=[r for r in off if r[name] is not None]
    offsets=[r[name]-r['first_over_2m'] for r in caught]
    same=[r for r in alarms if r['qwen'] is not None]
    return dict(backbone=rows[0]['backbone'],detector=name,episodes=len(rows),
                failures=sum(1-r['success'] for r in rows),successes=sum(r['success'] for r in rows),
                alarms=len(alarms),failure_alarms=sum(1-r['success'] for r in alarms),
                success_alarms=sum(r['success'] for r in alarms),
                ever_over_2m=len(off),alarms_in_over_2m=len(caught),
                alarms_never_over_2m=len(alarms)-len(caught),
                alarms_at_over_2m=sum(r[name+'_distance_m']>2 for r in alarms),
                alarms_after_return=sum(r[name+'_distance_m']<=2 and r[name]>=r['first_over_2m'] for r in caught),
                alarm_before_onset=sum(v<0 for v in offsets),median_signed_steps=med(offsets),
                median_nonnegative_steps=med([x for x in offsets if x>=0]),
                only_vs_qwen=len(alarms)-len(same),only_qwen=sum(r['qwen'] is not None for r in rows)-len(same),
                both_qwen=len(same),median_vs_qwen_steps=med([r[name]-r['qwen'] for r in same]))

def main():
    rows,timings=collect()
    summaries=[]
    cutoffs=[]
    for name in ('streamvln','asena'):
        arr=[r for r in rows if r['backbone']==name]
        assert len(arr)==100
        for det in ('qwen','qwen_before_terminal','moon','mia','mia_shared'):
            result=summary(arr,det)
            summaries.append(result)
            print(result)
        cutoffs.extend(summary(arr,f'moon_{tau:.2f}') for tau in MOON_TAU)
        print('fallback',sum(r['mia_fallback'] for r in arr),'length',sum(r['mia_truncated'] for r in arr))
        print('baseline',name,sum(r['success'] for r in arr),mean(r['spl'] for r in arr))
        for det in ('moon','mia'):
            sub=[s for s in timings if s['backbone']==name and s['detector']==det]
            print(name,det,'queries',sum(s['queries'] for s in sub))
    write_table(HERE/'paired.csv',rows)
    write_table(HERE/'summary.csv',summaries)
    write_table(HERE/'moon_thresholds.csv',cutoffs)
    write_table(OUT/'timings.csv',timings)
    (OUT/'summary.json').write_text(json.dumps(summaries,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
