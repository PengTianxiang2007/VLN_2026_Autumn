"""Merge disjoint runs only for a single fixed prompt and read policy per candidate."""
from stats import HERE,OUT,load,split,read,write,dump,digest,metrics,display,blind,dev,panels,labels,source
from motion import summary as motion
import sys,json,collections,math
def unify(v,phases):
    records={}; origins={}; mode=None; designs={}
    for phase in phases:
        spec=load(HERE/(phase+'.json'))
        assert digest(HERE/(phase+'.json'))==digest(OUT/phase/'design.json')
        assert spec['source']==digest(HERE/'experiment.py') and spec['split']==digest(HERE/'split.json')
        assert mode is None or mode==spec['modes'][v]
        mode=spec['modes'][v]
        rows=load(OUT/phase/(v+'.json'))
        assert set(rows)==set(spec['include']) and not set(records).intersection(rows)
        assert load(OUT/phase/'status.json')['phase']=='complete'
        designs[phase]=digest(HERE/(phase+'.json'))
        records.update(rows);origins.update(dict.fromkeys(rows,phase))
    assert set(records)==set(split['all'])
    selection=dict(variant=v,phases=phases,sha256=designs,source=spec['source'],split=spec['split'],**mode)
    return records,origins,selection
def process(target,plans):
    report=HERE/target;cache=OUT/target
    report.mkdir(exist_ok=True);cache.mkdir(exist_ok=True)
    groups={};sources={}
    for v in ('AJ','T','T0'):
        groups[v]=load(OUT/'control'/(v+'.json'))
        sources[v]=dict.fromkeys(groups[v],'control')
    for v,phases in plans.items():
        rows,origins,selection=unify(v,phases)
        groups[v]=rows;sources[v]=origins
        (report/('candidate_'+v+'.json')).write_text(json.dumps(selection,ensure_ascii=False,indent=2)+'\n')
    results=[];paired=[];coords=[];arms=[];deltas=[]
    for v,rows in groups.items():
        dump(cache/(v+'.json'),rows)
        m=metrics(v,rows,split['all'])
        assert (m['n'],m['success'],m['failure'],m['checks'])==(500,315,185,4349)
        m.update(mean=m['stored']/500,delta_pp=(m['alarm_tp']-153)*100/185,within_5pp=int(m['alarm_tp']>=144))
        display(m)
        results.append(m)
        if v!='AJ':coords.append(motion(target,v,'all'))
        for panel in ('valid','test'):
            s=metrics(v,rows,split[panel]);s.update(blind(rows,panel));s.update(panel=panel)
            arms.append(s)
        for k in split['all']:
            r=rows[k];ref=groups['AJ'][k]
            assert (r['tag'],r['success'],r['checks'],r['spl'])==(k,ref['success'],ref['checks'],ref['spl'])
            assert [w[:3] for w in r['windows']]==[w[:3] for w in ref['windows']]
            paired.append(dict(variant=v,phase=sources[v][k],tag=k,source_sha=source[k]['sha'],success=r['success'],spl=r['spl'],alarm=r['alarm'],early=r['early'],forks=len(r['records']),choices=sum(bool(f.get('choice')) for f in r['records'])))
        for base in ('AJ','T','T0'):
            if v==base:continue
            for h in (0,1):
                counts=collections.Counter((groups[base][k]['alarm'],r['alarm']) for k,r in rows.items() if r['success']==h)
                deltas.append(dict(reference=base,variant=v,outcome='success' if h else 'failure',
                    both=counts[1,1],new_only=counts[0,1],reference_only=counts[1,0],neither=counts[0,0]))
    write(report/'metrics.csv',results);write(report/'locations.csv',arms);write(report/'motion.csv',coords)
    write(report/'paired.csv',paired);write(report/'delta.csv',deltas)
    (report/'plan.json').write_text(json.dumps(plans,indent=2)+'\n')
if __name__=='__main__':
    target,*args=sys.argv[1:]
    assert args and target not in ('control','audit')
    selections={k:v.split(',') for k,v in [a.split(':') for a in args]}
    assert len(selections)==len(args)
    process(target,selections)
