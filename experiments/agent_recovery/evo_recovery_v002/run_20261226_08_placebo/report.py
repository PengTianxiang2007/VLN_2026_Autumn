"""Compare content controls with identical views, template, budget, and navigation seed."""
from donors import HERE,OUT,ORACLE,MEMORY,BASE,sample_before
import sys
sys.path.insert(0,str(HERE.parent))
from paired import read,describe,compare,dump,table,compact

ARMS=('original','prefix','history','reverse','repeat','foreign')


def collect():
    rows=[]
    donors=read(HERE/'donors.json')
    for i,r in enumerate(read(ORACLE/'matched.json')):
        eid=r['eid']
        folders=[d/'episodes'/('episode-'+eid) for d in (ORACLE,MEMORY,OUT)]
        if not all((p/'scored.json').is_file() for p in folders):continue
        scores=[read(p/'scored.json') for p in folders]
        assert all(s['eid']==eid and s['seed']==100 for s in scores)
        b=read(BASE/f'episode-{eid}/result.json')
        assert (b['episode_id'],b['instruction'],b['seed'],b['scene'])==(eid,r['original'],100,r['scene'])
        row=dict(eid=eid,seed=100,scene=r['scene'],initial=int(i<31),moving=int(r['goal_dist']>=3),
                 t=r['t'],h=r['h'],native=b['success'],native_spl=b['spl'],donor=donors[eid]['eid'])
        identical=True
        for j,arm in enumerate(ARMS):
            k=0 if not j else 1 if j<3 else 2
            v=read(folders[k]/(arm+'.json'))
            if not j:base=v
            assert v['episode_id']==eid and v['success']==scores[k]['success'][arm]
            assert v['xyz'][:r['h']+1]==base['xyz'][:r['h']+1] and v['point']['rng']==base['point']['rng']
            identical=identical and v['point']==base['point']
            if arm=='reverse':assert v['source']==sample_before(r['h'])[::-1] and v['owner']==eid
            if arm=='repeat':assert v['source']==[r['h']]*8 and v['frame_hashes']==[base['point']['rgb']]*8
            if arm=='foreign':
                assert v['owner']==donors[eid]['eid'] and v['source']==donors[eid]['ids']
            row[arm]=v['success']
            row[arm+'_spl']=v['spl']
            row[arm+'_first']=''.join(a[0].upper() for a in v['initial'])
            row[arm+'_steps']=len(v['actions'])
        row['identical']=int(identical)
        rows.append(row)
    return rows


def describe_group(rows):
    if not rows:return {'n':0}
    result=dict(n=len(rows))
    for k in ('native',*ARMS):result[k]=describe(rows,k)
    for control,arm in [('original','history'),('repeat','history'),('reverse','history'),
                        ('foreign','prefix'),('original','repeat'),('original','foreign')]:
        data=compare(rows,control,arm,ci=True)
        data['same_first']=sum(r[control+'_first']==r[arm+'_first'] for r in rows)
        result[arm+'_vs_'+control]=data
    return result


def main():
    rows=collect()
    if not rows:print('0/60');return
    valid=[r for r in rows if r['identical']]
    moving=[r for r in valid if r['moving']]
    groups={'all':rows,'matched':valid,'moving':moving,
            'initial':[r for r in valid if r['initial']],'later':[r for r in valid if not r['initial']],
            'moving_later':[r for r in moving if not r['initial']]}
    result={key:describe_group(group) for key,group in groups.items()}
    dest=HERE if len(rows)==60 else OUT
    dump(dest/'summary.json',result)
    table(dest/'paired.csv',rows)
    for name in ('all','moving','later'):
        if result[name]['n']:print(name,*(k+' '+compact(result[name][k]) for k in ('native',*ARMS)))


if __name__=='__main__':main()
