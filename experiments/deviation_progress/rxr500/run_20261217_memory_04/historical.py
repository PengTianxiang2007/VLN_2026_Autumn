"""Descriptive comparison on matched captures. No historical RxR outcomes before sealing."""
import sys,random
from paired import blocks,paired_effects
from report import HERE,read,save,score

def compare(versions,phase='confirm'):
    if phase=='heldF':
        import holdout
        assert holdout.SEALED.exists()
        lock=holdout.check()
        assert set(versions)<=set(lock['jobs'])
    else:
        assert phase=='confirm'
    dataset='open' if phase=='confirm' else 'F'
    folder=HERE.with_name('run_20261217_spatial_04')
    old={r['key']:r for r in read(folder/('cases_'+dataset+'.csv')) if r['version']=='M13-lite'}
    assert len(old)==(200 if dataset=='open' else 300)
    estimates=[];table=[]
    for v in versions:
        fresh=score(phase,v)
        assert len(fresh)==len(old)
        ref=[]
        for x in fresh:
            b=old[x['key']]
            assert int(b['seed'])==100 and x['episode']==b['episode'] and x['scene']==b['scene']
            assert x['success']==int(b['success']) and abs(x['spl']-float(b['spl']))<1e-5
            ref.append(dict(x,alarm=int(b['alarm']),early=int(b['early']),calls=int(b['requests'])))
        estimates.extend(paired_effects(fresh,ref,blocks(fresh),v,'M13-lite',random.Random(20261217)))
        for name,vals in [('M13-lite',ref),(v,fresh)]:
            if name=='M13-lite' and table:continue
            for exp in ('all','asena','streamvln'):
                group=[x for x in vals if exp in ('all',x['expert'])]
                row=dict(version=name,expert=exp,n=len(group),success=sum(x['success'] for x in group),
                         spl=round(sum(x['spl'] for x in group)/len(group),6),
                         mean_calls=sum(x['calls'] for x in group)/len(group))
                for z,kind in enumerate(('fail','success')):
                    for field in ('alarm','early'):
                        row[field+'_'+kind]=sum(x[field] for x in group if x['success']==z)
                table.append(row)
    save(HERE/('historical_'+dataset+'.csv'),table)
    save(HERE/('historical_deltas.csv' if dataset=='open' else 'historical_F_deltas.csv'),estimates)
    for r in table:
        if r['expert']=='all':print(r['version'],r['alarm_fail'],r['alarm_success'],r['mean_calls'])
if __name__=='__main__':
    if sys.argv[1]=='heldF':compare(sys.argv[2:],'heldF')
    else:compare(sys.argv[1:])
