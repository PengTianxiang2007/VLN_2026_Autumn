"""Paired behavior and task-level interactions at controlled handback headings."""
import gzip
import importlib.util
import json
import math
from statistics import mean
from run import YAW,ARMS,HERE,ROOT,OUT,read,extra
from paired import project,compact,compare,describe,table,dump
spec=importlib.util.spec_from_file_location('xstats',HERE.parent/'run_20261226_04_crossed/report.py')
xstats=importlib.util.module_from_spec(spec)
spec.loader.exec_module(xstats)


def gather():
    tasks=ROOT.parents[2]/'resources/assets/StreamVLN/r2r/val_unseen/val_unseen.json.gz'
    db={str(e['episode_id']):e for e in json.load(gzip.open(tasks))['episodes']}
    rows=[]
    for r in read(OUT/'heading.json'):
        e=r['eid']
        folder=OUT/f'episodes/episode-{e}'
        if not (folder/'scored.json').is_file():continue
        s=read(folder/'scored.json')
        assert s['eid']==e and s['seed']==100
        row={k:r[k] for k in ('eid','scene','src','native','native_spl','side','h','goal_dist','dt','dh','sh')}
        row.update(seed=100,capped=0)
        h=r['h']+6
        path=db[e]['reference_path']
        for st in YAW:
            for arm in ARMS:
                k=st+'_'+arm
                q=read(folder/(k+'.json'))
                if k=='aligned_original':
                    base=q
                    row['turn_drift_m']=max(math.dist(q['xyz'][r['h']],p) for p in q['xyz'][r['h']:h+1])
                    assert row['turn_drift_m']<1e-5
                if arm=='original':control=q
                assert q['xyz'][:h+1]==base['xyz'][:h+1] and q['hashes']==base['hashes']
                assert q['point']==control['point'] and q['success']==s['success'][k]
                proj=[project(p,path) for p in q['xyz'][h+1:h+17]]
                ok16=int(q['success'] and len(q['actions'])<=16)
                plan=q['initial']
                first_turn=next((a for a in plan if a in ('left','right')),None)
                ideal='right' if r['side']==2 else 'left'
                row[k]=q['success']
                row[k+'_spl']=q['spl']
                row[k+'_forward']=int(q['actions'][0]==1)
                row[k+'_first']=''.join(x[0].upper() for x in plan)
                row[k+'_correct_turn']=int(first_turn==ideal) if st=='side' else None
                row[k+'_progress16']=int(ok16 or any(d<=1. and u-r['sh']>=1. for d,u in proj))
                row[k+'_off16']=int(any(d>1. for d,u in proj))
                row[k+'_steps']=h+len(q['actions'])
                row['capped']|=int(row[k+'_steps']==500)
            for a,b in [('history','original'),('repeat','original'),('history','repeat')]:
                for suffix in ('','_spl'):
                    row[st+'_'+a+'_minus_'+b+suffix]=row[st+'_'+a+suffix]-row[st+'_'+b+suffix]
        rows.append(row)
    return rows


def summarize(rows):
    if not rows:return dict(n=0)
    out=dict(n=len(rows),native=describe(rows,'native'),capped=sum(r['capped'] for r in rows))
    for a,b in [('history','original'),('repeat','original'),('history','repeat')]:
        name=a+'_minus_'+b
        out[name]=xstats.crossover(rows,'aligned_'+name,'side_'+name)
        for st in YAW:out[st+'_'+name]=compare(rows,st+'_'+b,st+'_'+a)
    for st in YAW:
        for a in ARMS:
            k=st+'_'+a
            data=describe(rows,k)
            for label in ('forward','progress16','off16','correct_turn'):
                if label=='correct_turn' and st=='aligned':continue
                data[label]=sum(r[k+'_'+label] for r in rows)
            out[k]=data
    return out


def main():
    rows=gather()
    if not rows:print('0 scored');return
    info={}
    for group in ('new','open'):
        items=[r for r in rows if r['src']==group]
        if not items:continue
        d=summarize(items)
        info[group]=d
        info[group+'_uncapped']=summarize([r for r in items if not r['capped']])
        print(group,'native',compact(d['native']))
        for st in YAW:print(st,*(a+' '+compact(d[st+'_'+a]) for a in ARMS))
        print(d['history_minus_original'])
    dest=HERE if len(rows)==read(HERE/'selection.json')['n'] else OUT
    dump(dest/'summary.json',info)
    table(dest/'paired.csv',rows)


if __name__=='__main__':main()
