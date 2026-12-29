"""CPU-only, after all scores have been recorded. No input back into any arm."""
from prepare import HERE,ROOT,BASE,MANIFEST,read,sha
import csv,gzip,json,math,sys,os
from pathlib import Path
from statistics import median

sys.path.insert(0,str(BASE))
from geometry import Walker
from paired import dump,project,table


def rows(name):
    with (HERE/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


def moved(x,t,h):
    return math.fsum(math.dist(a,b) for a,b in zip(x[t:h],x[t+1:h+1]))


def main():
    assert os.getenv('CUDA_VISIBLE_DEVICES')=='', 'Only CPU verification is needed'
    scores=read(HERE/'summary.json')
    ids=read(HERE/'design.json')['ids']
    assert scores['integrity']['pairs']==100 and scores['integrity']['seal']==sha(HERE/'design.json')
    rand=MANIFEST.with_name('rand100.json.gz')
    with gzip.open(rand) as f: tasks={str(x['episode_id']):x for x in json.load(f)['episodes']}
    runs=rows('arms')
    paired=rows('paired')
    assert [p['eid'] for p in paired]==ids and len(ids)==len(tasks)==100
    branches={(r['eid'],r['arm']):r for r in runs}
    assert len(runs)==len(branches)==400
    decisions={(r['eid'],r['arm'],int(r['decision'])):r for r in rows('interventions')}
    w=Walker(ROOT)
    checks=[]
    reports=[]
    for p in paired:
        e=p['eid']
        task=tasks[e]
        assert Path(task['scene_id']).stem==p['scene']
        first=int(p['t']) if int(p['alarm']) else None
        ref=task['reference_path']
        traces={}
        for k in 'ABCD':
            row=branches[e,k]
            actions=row['actions']
            assert len(actions)==int(row['steps'])
            assert int(p[k])==int(row['success']) and float(p[k+'_spl'])==float(row['spl'])
            x=traces[k]=w.replay(task,actions,dict(success=int(row['success']),spl=float(row['spl'])))
            d0=w.geodesic(x[0])
            d=w.geodesic(x[-1])
            path=moved(x,0,len(actions))
            ok=int(actions.endswith('S') and d<3.0)
            spl=ok*d0/max(d0,path)
            checks.append(dict(eid=e,arm=k,scene=p['scene'],seed=p['seed'],steps=len(actions),stop=int(actions.endswith('S')),
                    d_start_m=d0,d_goal_m=d,travel_m=path,scored=int(row['success']),verified_sr=ok,
                    scored_spl=float(row['spl']),verified_spl=spl,abs_spl_error=abs(float(row['spl'])-spl)))
            # Identical prefix in the same deterministic simulator, including the alert observation.
            n=first+1 if first is not None else len(x)
            assert len(x)>=n and len(traces['A'])>=n
            assert max(math.dist(a,b) for a,b in zip(traces['A'][:n],x[:n]))<1.e-5
        if first is None: continue
        h=int(p['first_b_or_c_h'])
        one,two=(min((z for (i,m,_),z in decisions.items() if i==e and k==m),
                     key=lambda z:int(z['decision'])) for k in 'BC')
        a=int(one['anchor'])
        assert 0<=a<=first<=h<=500
        for q in (one,two):
            assert int(q['alarm'])==first and int(q['handback'])==h and int(q['anchor'])==a
            assert q['commands']==p['first_plan']
        x=traces['B']
        assert max(math.dist(u,v) for u,v in zip(x[:h+1],traces['C'][:h+1]))<1.e-5
        r0,r1=project(x[first],ref)[0],project(x[h],ref)[0]
        gap0,gap1=math.dist(x[first],x[a]),math.dist(x[h],x[a])
        reports.append(dict(eid=e,seed=p['seed'],scene=p['scene'],stop=p['stop'],D_first=p['D_first'],
                  alarm=first,anchor=a,handback=h,plan=p['first_plan'],used=h-first,
                  forward=p['first_plan'].count('F'),unreversed=int(one['not_reversed']),
                  travel_m=moved(x,first,h),translation_m=math.dist(x[first],x[h]),
                  to_anchor_start_m=gap0,to_anchor_end_m=gap1,
                  to_path_start_m=r0,to_path_end_m=r1,
                  **{k:int(p[k]) for k in 'ABCD'},D_only=int(p['D_only'])))
    assert len(reports)==scores['alarm']['n']
    audit=dict(checked=len(checks),errors_sr=sum(r['scored']!=r['verified_sr'] for r in checks),
               max_abs_spl_error=max(r['abs_spl_error'] for r in checks),
               episodes=100,identical_releases=len(reports),dataset_sha=sha(rand),
               moved=sum(r['travel_m']>.01 for r in reports),
               translated=sum(r['translation_m']>.01 for r in reports),
               closer_anchor=sum(r['to_anchor_start_m']-r['to_anchor_end_m']>.01 for r in reports),
               median_travel_m=median(r['travel_m'] for r in reports),
               median_before_m=median(r['to_anchor_start_m'] for r in reports),
               median_after_m=median(r['to_anchor_end_m'] for r in reports))
    # Descriptive counts only. Choice of D is not conditioned on where B or C ended.
    for key,f in [('moved_one_cm',lambda r:r['travel_m']>.01),
                  ('within_1m',lambda r:r['to_path_end_m']<=1),
                  ('back_within_1m',lambda r:r['to_path_start_m']>1 and r['to_path_end_m']<=1)]:
        part=[r for r in reports if f(r)]
        audit[key]=dict(n=len(part),**{k:sum(r[k] for r in part) for k in ['A','B','C','D','D_only']})
    table(HERE/'geometry.csv',checks)
    table(HERE/'rollback.csv',reports)
    dump(HERE/'geometry.json',audit)
    print(audit)

if __name__=='__main__':main()
