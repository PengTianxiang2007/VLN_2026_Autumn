"""Keep all matched ASENA episodes and use the same paired contrasts as #13."""
import gzip
import json
import importlib.util
import math
from rollout import HERE,ROOT,OUT,OLD,HEADING,cohort,engine,side,read,ARMS,ANGLES
from paired import describe,compact,table,dump,project
# Only the pure analysis function, isolated from either expert runtime.
spec=importlib.util.spec_from_file_location('contrast13',HEADING/'report.py')
# 13 imports its own runner as 'run'. Load that path explicitly, not 09's.
import sys
sys.path.insert(0,str(HEADING))
prior=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)


def gather():
    items=cohort()
    dest=lambda r:OUT/'episodes'/('episode-'+r['eid'])
    assert all((dest(r)/'scored.json').exists() for r in items)
    source=ROOT.parents[2]/'resources/assets/StreamVLN/opennav100/rand100.json.gz'
    with gzip.open(source,'rt') as f:db={str(e['episode_id']):e for e in json.load(f)['episodes']}
    rows,detail,frames=[],[],[]
    for r in items:
        e=r['eid']
        record=read(dest(r)/'scored.json')
        path=db[e]['reference_path']
        assert (record['seed'],record['eid'])==(100,e)
        a=read(engine.BASE/('episode-'+e)/'result.json')
        assert (a['episode_id'],a['seed'],a['instruction'],a['expert'],a['scene'])==(e,100,r['original'],'asenavln',r['scene'])
        h=r['h']+6
        sign=side(e,r['scene'])
        other='right' if sign==2 else 'left'
        row=dict(eid=e,seed=100,scene=r['scene'],native=a['success'],native_spl=a['spl'],
                 side=sign,t=r['t'],h=h,goal=r['goal_dist'],capped=0)
        for st in ANGLES:
            for arm in ARMS:
                k=st+'_'+arm
                q=read(dest(r)/(k+'.json'))
                assert record['success'][k]==q['success']
                assert (q['yaw'],q['arm'],q['episode_id'])==(st,arm,e)
                if k=='aligned_original':base=q
                if arm=='original':ref=q
                assert base['history']==q['history'] and base['xyz'][:h+1]==q['xyz'][:h+1]
                assert ref['point']==q['point'] and q['point']['rng']==base['point']['rng']
                assert q['turns']==[sign]*3+[sign if st=='side' else 5-sign]*3
                if arm!='original':
                    assert q['inputs'] and len(q['frames'])==8
                    assert all(z['sources']==engine.sources(z['slots'],r['h'],arm) for z in q['inputs'])
                    def physical(i):return i if i<r['h'] else i+6
                    for generation,v in enumerate(q['inputs']):
                        ids=[physical(i) for i in v['slots']]
                        sources=[physical(i) for i in v['sources']]
                        assert all(z<r['h'] or z>=h for z in ids+sources)
                        assert ids[-1]==sources[-1] and (generation>0 or ids==q['frames'])
                        assert all(z==i or (arm=='repeat' and i<r['h'] and z==h) for i,z in zip(ids,sources))
                        frames.append(dict(eid=e,scene=r['scene'],yaw=st,arm=arm,call=generation,
                                   current=ids[-1],session_time=v['slots'][-1],slot_frames=' '.join(map(str,ids)),
                                   source_frames=' '.join(map(str,sources))))
                p=q['initial']
                turn=next((v for v in p if v in ('left','right')),None)
                steps=h+len(q['actions'])
                assert len(q['xyz'])==steps+1 and steps<=500 and q['actions']
                points=[project(z,path) for z in q['xyz'][h+1:h+17]]
                row.update({k:q['success'],k+'_spl':q['spl'],k+'_steps':steps,
                       k+'_forward':int(q['actions'][0]==1),k+'_first':''.join(x[0].upper() for x in p),
                       k+'_correct_turn':int(turn==other) if st=='side' else None,
                       k+'_progress16':int(any(d<=1. and u-r['sh']>=1. for d,u in points) or
                                               (q['success'] and len(q['actions'])<=16)),
                       k+'_off16':int(any(d>1 for d,_ in points))})
                row['capped']|=int(steps==500)
                detail.append(dict(eid=e,seed=100,scene=r['scene'],yaw=st,arm=arm,t=r['t'],handback=h,
                       takeovers=1,moves=h-r['t'],total_moves=h-r['t'],steps=steps,since_takeover=q['elapsed'],
                       elapsed=q['total_seconds'],native=a['success'],native_spl=a['spl'],success=q['success'],spl=q['spl'],
                       sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None))
            for u,v in [('history','original'),('repeat','original'),('history','repeat')]:
                for z in ('','_spl'):
                    row[f'{st}_{u}_minus_{v}{z}']=row[f'{st}_{u}{z}']-row[f'{st}_{v}{z}']
        rows.append(row)
    return rows,detail,frames


if __name__=='__main__':
    rows,detail,frames=gather()
    assert len(rows)==22 and len(detail)==132
    d=prior.summarize(rows)
    print('asena',compact(d['native']))
    for st in ANGLES:print(st,*(a+' '+compact(d[st+'_'+a]) for a in ARMS))
    print(d['history_minus_original'])
    table(HERE/'paired.csv',rows)
    table(HERE/'arms.csv',detail)
    table(HERE/'frames.csv',frames)
    dump(HERE/'summary.json',d)
