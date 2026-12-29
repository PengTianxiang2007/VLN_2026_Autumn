from setup_paths import *
from evaluate import summary,table
from reconcile import alarms

def collect(test=False):
    if test:
        keys=[e['case'] for e in read(HERE/'reserved.json')['rxr']]
        assert len(keys)==150 and all((TARGET/'test'/(k+'.json')).exists() for k in keys)
        labels={r['case']:r for r in rows(TEST)}
        distances=read(RXR/'distances.json')
        versions=[50,read(HERE/'frozen.json')['version']]
        group='test'
    else:
        keys=[c['key'] for c,p in dev()]
        labels={r['backbone']+'-'+r['episode_id']:r for r in rows(D.parent/REF/'paired.csv') if r['seed']=='100'}
        distances={k:v['distances'] for k,v in read(PREV.parent/REF/'distances.json').items()}
        versions=range(50,59)
        group='dev'
    data=[]
    for k in keys:
        windows=read((TARGET if test else OUT)/group/(k+'.json'))['windows']
        lab=labels[k]
        ds=distances[k]
        for version in versions:
            levels=list(alarms(windows,version))
            if test:
                assert levels==[w['selected_level' if version==50 else 'reconciled'] for w in windows]
            rec=dict(key=k,version=version,expert='streamvln' if test else k.split('-')[0],
                     episode=lab['episode_id'],scene=lab.get('scene',lab.get('scene_id')),
                     success=int(lab['success']),spl=float(lab['spl']),over=int(max(ds)>2))
            for mode,th in [('strict',2),('broad',1)]:
                hits=[w for w,a in zip(windows,levels) if a>=th]
                rec[mode]=hits[0]['end'] if hits else ''
                rec[mode+'_early']=int(bool(hits and not hits[0]['stop']))
                rec[mode+'_during']=int(any(not w['stop'] and ds[w['end']]>2 for w in hits))
            data.append(rec)
    stats=[]
    for v in versions:
        part=[r for r in data if r['version']==v]
        groups={'all':part}
        if not test:
            for b in ('asena','streamvln'):groups[b]=[r for r in part if r['expert']==b]
            for scene in sorted({r['scene'] for r in part}):groups['without '+scene]=[r for r in part if r['scene']!=scene]
        for g,subset in groups.items():
            for mode in ('strict','broad'):
                result=summary(subset,mode)
                stats.append(dict(version=v,expert=g,mode=mode,**result))
                if g=='all':print(v,mode,*result.values())
    table(HERE/(group+'_cases.csv'),data)
    table(HERE/(group+'_metrics.csv'),stats)
if __name__=='__main__':collect('test' in sys.argv)
