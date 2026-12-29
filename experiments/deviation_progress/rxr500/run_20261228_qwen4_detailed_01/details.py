"""Read actual model responses, including rejected forks, after inference."""
import sys
from stats import HERE,OUT,load,write,ThreadPoolExecutor,Counter,folder
def one(p):
    r=load(p)
    rec=r['input'];k=rec['kind']
    if k not in ('initial','segment'):return []
    prior=rec['data'].get('prior',{})
    return [p.parent.name,r['tokens'],rec['frames'],r['answer']['forks'],prior]
def audit(phase,v):
    rows=load(OUT/phase/(v+'.json'))
    actual=load(HERE/(phase+'.json'))['modes'][v]['read'] if phase!='control' else v=='T'
    files=[folder(phase,v,k)/f'call-{i:04d}.json' for k,r in rows.items() for i in range(r['calls'])]
    c=Counter();errors=[]
    with ThreadPoolExecutor(10) as pool:
        for x in pool.map(one,files):
            if not x:continue
            k,t,views,fs,prior=x
            if prior:
                assert set(prior)==({'last_fact','proof','latest_fork'} if actual else {'last_fact','proof'})
                c['read']+=bool(prior.get('latest_fork'))
            c['win']+=1;c['out']+=t;c['emitted']+=len(fs)
            for f in fs:
                at=f['at']
                cause=''
                if len(set(a.strip() for a in f['exits'] if a.strip()))<2:cause='one_exit'
                elif at not in views:cause='old_frame' if at<views[0] else 'unshown'
                if cause:c[cause]+=1;errors.append(dict(tag=k,views=views,cause=cause,**f))
                if cause and at==(prior.get('latest_fork') or {}).get('at'):c['echo']+=1
    assert len(errors)==sum(r['rejected'] for r in rows.values()),(v,len(errors))
    if errors:write(HERE/phase/('rejections_'+v+'.csv'),errors)
    return dict(variant=v,**{k:c[k] for k in ['win','read','emitted','one_exit','unshown','old_frame','echo']},avg_out=round(c['out']/c['win'],2))
if __name__=='__main__':
    phase=sys.argv[1]
    vs=sys.argv[2:] or list(load(HERE/(phase+'.json'))['modes'])
    results=[]
    for v in vs:
        d=audit(phase,v);results.append(d);print(*d.values(),flush=True)
    if len(results)>0:write(HERE/phase/'emission.csv',results)
