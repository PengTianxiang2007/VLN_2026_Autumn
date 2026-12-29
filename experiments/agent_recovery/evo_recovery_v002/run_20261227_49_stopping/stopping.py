"""Post hoc stopping audit. Only reference geometry on completed episodes."""
import csv
import gzip
import json
import math
from pathlib import Path
from statistics import mean, median
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
BASE=HERE.parent
OUT=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
sys.path.insert(0,str(BASE))
from paired import read,dump,table,compare,describe,compact
from geometry import Walker

NAMES={3:'03_oracle',6:'06b_state',8:'08_placebo',9:'09_asena',26:'26_suffix',37:'37_replication'}
DIRS={i:BASE/('run_20261226_'+n) for i,n in NAMES.items()}
FILES={i:OUT/p.name for i,p in DIRS.items()}
N={3:60,9:34,26:106,37:106}
ARMS={3:{'cold':(3,'original'),'history':(6,'history'),'prefix':(6,'prefix'),
         'repeat':(8,'repeat'),'reverse':(8,'reverse'),'foreign':(8,'foreign')},
      9:{a:(9,tag) for a,tag in [('cold','original'),('history','history'),('repeat','repeat'),('reverse','reverse')]},
      26:{a:(26,tag) for a,tag in [('cold','full'),('history','warm_full'),('cut','cut'),('history_cut','warm_cut')]},
      37:{a:(37,'restored_'+tag) for a,tag in [('cold','original'),('prefix','prefix'),('repeat','repeat')]}}
KEYS=('stop','stop1','stop4','stop16','stop32','ok1','ok4','ok16','ok32','capped','ever_inside',
      'missed','exit_after_entry','exit_success','success_without_exit','immediate_translation')


def letters(a):
    return ''.join('SFLR'[i] for i in a)


def records(study):
    if study==37:
        assert (DIRS[37]/'summary.json').is_file() and (DIRS[37]/'independent_cold.json').is_file()
    data=read(FILES[study]/'matched.json') if study in (3,9) else read(FILES[26]/'eval/prefixes.json')
    filename=DIRS[study]/('evaluation.csv' if study==26 else 'paired.csv')
    with filename.open() as f:
        scores={r['eid']:r for r in csv.DictReader(f)}
    assert len(data)==len({r['eid'] for r in data})==N[study]
    for r in data:
        e=r['eid']
        s=scores[e]
        assert s['seed']=='100' and s['scene']==r['scene'] and int(s['h'])==r['h']
        yield r,int(float(s['native'])),float(s['native_spl'])


def branch(meta,index,key):
    e=meta['eid']
    if index==26:
        parent=FILES[index]/'eval/eval'/('episode-'+e)
        rec=read(parent/'scored.json')
        tag=rec['aliases'].get(key,key)
        q=rec['trials'][tag]
        assert q==read(parent/(tag+'.json'))
        point=read(parent/'commit.json')['point']
        seq=q['actions']
        elapsed=q['seconds']
        own=q['since_takeover'] if tag==rec['choice'] else None
    else:
        parent=FILES[index]/'episodes'/('episode-'+e)
        rec=read(parent/'scored.json')
        tag=rec.get('alias',{}).get(key,key)
        q=read(parent/(tag+'.json'))
        point=q['point']
        seq=letters(meta['actions']+q['actions'])
        assert rec['success'][key]==q['success']
        elapsed=q['elapsed']
        own=q.get('intervention_seconds')
    assert q['scene']==meta['scene'] and q['episode_id']==e and rec['seed']==100
    assert seq.startswith(letters(meta['actions'])) and len(meta['actions'])==meta['h']
    return seq,q,point,elapsed,own,tag


def measure(w,ep,r,seq,q):
    xyz=w.replay(ep,seq,q)
    h=r['h']
    if 'xyz' in q:
        assert len(xyz)==len(q['xyz']) and max(math.dist(p,a) for p,a in zip(xyz,q['xyz']))<.003
    start=xyz[h]
    assert math.dist(start,r['xyz'])<.003
    tail=seq[h:]
    assert tail and 'S' not in tail[:-1]
    # Cache repeated positions inside one episode (turns, stop and blocked translations).
    cache={}
    distances=[]
    for p in xyz[h:]:
        key=tuple(float(v) for v in p)
        if key not in cache:
            cache[key]=w.geodesic(p)
        distances.append(cache[key])
    assert abs(distances[0]-r['goal_dist'])<.01
    inside=[v<3. for v in distances]
    assert inside[0]==(r['goal_dist']<3.)
    # A location after the 500th command is unusable if there was no stop action left.
    legal=inside[:-1]
    enter=next((j for j,v in enumerate(legal) if v),None)
    leave=next((j for j,v in enumerate(inside) if enter is not None and j>enter and not v),None)
    stop=int(tail[-1]=='S')
    succ=q['success']
    assert int(inside[-1] and stop)==succ
    def first(k):
        return int(stop and len(tail)<=k)
    return dict(success=succ,spl=q['spl'],steps=len(seq),after=len(tail),turns=tail.count('L')+tail.count('R'),
                stop=stop,immediate_translation=int(tail[0]=='F'),capped=int(len(seq)==500),
                ever_inside=int(enter is not None),missed=int(not succ and enter is not None),
                exit_after_entry=int(leave is not None),exit_success=int(bool(succ) and leave is not None),
                success_without_exit=int(bool(succ) and leave is None),entry=enter,left=leave,
                final_dist=distances[-1],first8=tail[:8],
                **{'stop'+str(k):first(k) for k in (1,4,16,32)},
                **{'ok'+str(k):first(k)*succ for k in (1,4,16,32)})


def summarize(rows,arms):
    info=dict(n=len(rows),native=describe(rows,'native'))
    for a in arms:
        rec=info[a]=describe(rows,a)
        rec.update({k:sum(r[a+'_'+k] for r in rows) for k in KEYS})
        rec.update(median_steps=median(r[a+'_after'] for r in rows),mean_steps=mean(r[a+'_after'] for r in rows))
        assert rec['ever_inside']==rec['missed']+rec['success']
        if a!='cold':
            change=compare(rows,'cold',a)
            rec.update(wins=change['win'],losses=change['loss'])
    return info


def audit(study,db,w,outcomes):
    group=[]
    for r,native,spl in records(study):
        e=r['eid']
        h=r['h']
        item=dict(study=study,eid=e,seed=100,scene=r['scene'],t=r['t'],h=h,
             start_m=r['goal_dist'],near=int(r['goal_dist']<3.),moves=h-r['t'],takeovers=1,total_moves=h-r['t'],
             native=native,native_spl=spl,sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None)
        row=dict(item)
        for a,(source,key) in ARMS[study].items():
            seq,q,point,elapsed,since,actual=branch(r,source,key)
            data=measure(w,db[e],r,seq,q)
            if a=='cold':
                fixed=point
            assert all(point[v]==fixed[v] for v in ('xyz','xyzw','rgb'))
            for v in ['depth','rng']:
                if v in fixed and v in point:
                    assert fixed[v]==point[v]
            outcomes.append(dict(item,arm=a,source=source,actual=actual,seconds=elapsed,
                           since_takeover=since,**data))
            for k,v in data.items():
                row[a if k=='success' else a+'_'+k]=v
        group.append(row)
    return group


def main(option):
    assert option in ('initial','followup')
    src=ROOT.parents[2]/'resources/assets/StreamVLN/r2r/val_unseen/val_unseen.json.gz'
    with gzip.open(src,'rt') as f:
        db={str(r['episode_id']):r for r in json.load(f)['episodes']}
    w=Walker(ROOT)
    trials,rows,report=[],[],{}
    for study in ([3,9,26] if option=='initial' else [37]):
        group=audit(study,db,w,trials)
        rows.extend(group)
        info=report[str(study)]={}
        for key in ['near','moving']:
            included=[r for r in group if r['near']==int(key=='near')]
            data=info[key]=summarize(included,ARMS[study])
            print(study,key,'native',compact(data['native']))
            for a in ARMS[study]:
                s=data[a]
                print(a,compact(s),'ok1/4/16',s['ok1'],s['ok4'],s['ok16'],
                      'exit',s['exit_after_entry'],'return',s['exit_success'],'missed',s['missed'])
    table(HERE/(option+'_arms.csv'),trials)
    table(HERE/(option+'_paired.csv'),rows)
    dump(HERE/(option+'.json'),report)


if __name__=='__main__':
    main(sys.argv[1])
