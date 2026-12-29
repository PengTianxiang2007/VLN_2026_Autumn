"""Post-seal readout. Resample whole scenes, retaining paired routes and experts."""
import csv,json,sys
from pathlib import Path
from statistics import mean
from collections import defaultdict,Counter
import numpy as np

HERE=Path(__file__).resolve().parent
LANDMARK=HERE.with_name('run_20261217_spatial_03')
LITE=HERE.with_name('run_20261217_spatial_04')
NUM=('success','alarm','early','wide','wide_early','extra','requests','with_five')
FLOAT=('spl','probe_s','service_s')
N_DRAW=4000
RNG=20261217


def load(group):
    paths=[HERE/f'cases_{group}.csv',HERE/f'support_cases_{group}.csv']
    if (LANDMARK/'locked.json').is_file() and json.loads((LANDMARK/'locked.json').read_text())['finalists']:
        paths.append(LANDMARK/f'cases_{group}.csv')
    if group=='F':
        assert (HERE/'both_sealed.json').is_file()
        if len(paths)>2:assert (LANDMARK/'predictions_F.json').exists()
    if (LITE/'admission.json').is_file() and (LITE/f'cases_{group}.csv').is_file():
        assert (LITE/f'predictions_{group}.json').is_file()
        paths.append(LITE/f'cases_{group}.csv')
    result=defaultdict(dict)
    for path in paths:
        with path.open() as f:
            for row in csv.DictReader(f):
                v,k=row['version'],row['key']
                for col in NUM:row[col]=int(row[col])
                for col in FLOAT:row[col]=float(row[col])
                assert row['group']==group and row['seed']=='100'
                assert row['early']<=row['alarm']<=row['wide']
                if k in result[v]:
                    assert all(result[v][k][field]==row[field] for field in row if field!='arm')
                else:result[v][k]=row
    ref=result['v106']
    assert len(ref)==(200 if group=='open' else 300)
    for v,rows in result.items():
        assert rows.keys()==ref.keys()
        for k,r in rows.items():
            assert all(r[q]==ref[k][q] for q in ('episode','scene','expert','success','spl'))
            assert r['parent']==ref[k]['first']
    return result


def rate(n,d):return round(100*n/d,2) if d else None


def interval(rows,ref,flag,target):
    # The point estimate is trajectory-weighted. The interval is descriptive,
    # preserving within-scene clustering, not an independent episode test.
    values=defaultdict(lambda:[0,0])
    for x in rows:
        acc=values[x['scene']]
        if x['success']==target:
            acc[0]+=x[flag]-ref[x['key']][flag]
            acc[1]+=1
    nums=np.array(list(values.values()),dtype=np.int64)
    if len(nums)<2 or not nums[:,1].sum():return None,None,None
    gen=np.random.default_rng(RNG)
    idx=gen.integers(len(nums),size=(N_DRAW,len(nums)))
    delta,n=nums[idx].sum(1).T
    pct=100*delta[n>0]/n[n>0]
    lo,hi=np.quantile(pct,[.025,.975])
    return rate(*nums.sum(0)),round(float(lo),2),round(float(hi),2)


def deltas(rows,ref):
    out={}
    for field,outcome,prefix in [('alarm',0,'hit'),('alarm',1,'alert'),('early',0,'early_hit')]:
        mid,lo,hi=interval(rows,ref,field,outcome)
        out.update({prefix+'_pp':mid,prefix+'_lo':lo,prefix+'_hi':hi})
    return out


def summary(g,policy,expert,rows,ref):
    success=[x for x in rows if x['success']]
    failed=[x for x in rows if not x['success']]
    total=lambda a,k:sum(x[k] for x in a)
    hits=total(failed,'alarm')
    alerts=total(success,'alarm')
    changed=Counter((x['success'],x['alarm']) for x in rows if x['alarm']!=ref[x['key']]['alarm'])
    differences=deltas(rows,ref)
    return dict(group=g,version=policy,expert=expert,trajectories=len(rows),
        routes=len(set((x['scene'],x['episode']) for x in rows)),scenes=len(set(x['scene'] for x in rows)),
        sr_n=len(success),sr_pct=rate(len(success),len(rows)),mean_spl=round(mean(x['spl'] for x in rows),6),
        failures=len(failed),hits=hits,hit_pct=rate(hits,len(failed)),alerts=alerts,
        alert_pct=rate(alerts,len(success)),under_20=int(5*alerts<len(success)),
        early_hits=total(failed,'early'),early_alerts=total(success,'early'),
        early_hit_pct=rate(total(failed,'early'),len(failed)),early_alert_pct=rate(total(success,'early'),len(success)),
        stop_only_hits=hits-total(failed,'early'),early_five=total(failed,'with_five'),
        wide_hits=total(failed,'wide'),wide_alerts=total(success,'wide'),
        wide_hit_pct=rate(total(failed,'wide'),len(failed)),wide_alert_pct=rate(total(success,'wide'),len(success)),
        flagged_failure_pct=rate(hits,alerts+hits),
        newly_hit=changed[0,1],no_longer_hit=changed[0,0],newly_alerted=changed[1,1],no_longer_alerted=changed[1,0],
        **differences,extra_calls=total(rows,'extra'),calls=round(total(rows,'requests')/len(rows),3),
        mean_service_s=round(mean(x['service_s'] for x in rows),3),
        p50_service_s=round(float(np.median([x['service_s'] for x in rows])),3),
        p90_service_s=round(float(np.percentile([x['service_s'] for x in rows],90)),3))


def write(path,rows):
    with path.open('w',newline='') as f:
        table=csv.DictWriter(f,fieldnames=list(rows[0]))
        table.writeheader()
        table.writerows(rows)


def collect(groups):
    result=[]
    for g in groups:
        versions=load(g)
        for version,cases in versions.items():
            for expert in ('asena','streamvln','both'):
                rows=[r for r in cases.values() if expert=='both' or r['expert']==expert]
                result.append(summary(g,version,expert,rows,versions['v106']))
    # Do not mark OpenNav-only rejected candidates as passing generalization.
    available=defaultdict(set)
    for item in result:
        available[item['version']].add(item['group'])
    return [item for item in result if available[item['version']]==set(groups)]


def comparison(rows):
    out=[]
    for name in dict.fromkeys(r['version'] for r in rows):
        part=[r for r in rows if r['version']==name]
        by_batch=defaultdict(dict)
        for r in part:by_batch[r['group']][r['expert']]=r
        def worst(batch):return max(batch[e]['alert_pct'] for e in ('asena','streamvln'))
        v=dict(version=name)
        valid=set(by_batch)=={r['group'] for r in rows}
        for group,a in by_batch.items():
            b=a['both']
            passes=all(a[e]['under_20'] for e in ('asena','streamvln'))
            valid=valid and passes
            v.update({group+'_'+k:b[k] for k in ('hits','failures','alerts','sr_n','early_hits','early_alerts')})
            v[group+'_asena_pct']=a['asena']['alert_pct']
            v[group+'_streamvln_pct']=a['streamvln']['alert_pct']
            v[group+'_passes']=int(passes)
        v['all_pass']=int(valid)
        out.append(v)
    return out


if __name__=='__main__':
    historical=sys.argv[1:]==['--historical']
    groups=('open','D','E') if historical else ('open','D','E','F')
    rows=collect(groups)
    path=HERE if not historical else HERE.parents[3]/'outputs/deviation_progress/rxr500'/HERE.name
    write(path/'paired_summary.csv',rows)
    write(path/'comparisons.csv',comparison(rows))
    for r in rows:
        if r['group']==groups[-1] and r['expert']=='both':
            print(r['version'],r['hits'],r['alerts'],r['early_hits'],r['hit_pp'],r['hit_lo'],r['hit_hi'])
