"""Offline identification of wrong stops and post-alarm difficulty. No generated route is executed."""
from collections import Counter
import gzip
import json
import os
from pathlib import Path
from statistics import mean,median
import sys
import tarfile
from read import raw,OUT,HERE,ROOT,PREV,MODES
sys.path.insert(0,str(HERE.parent))
from paired import table,dump,project,describe
from geometry import Walker


def read_first(folder):
    s=raw(folder/'scored.json')
    with tarfile.open(folder/s['archive'],'r:') as tf:
        row=next(v for v in map(json.loads,tf.extractfile('events.jsonl')) if v.get('job')=='assess')
    return s,row


def summary(rows):
    base=dict(n=len(rows),native=describe(rows,'native'),
              at_goal=sum(r['at_goal'] for r in rows),off=sum(r['off'] for r in rows))
    for m in MODES:
        valid=[r for r in rows if r[m+'_valid']]
        decided=[r for r in valid if r[m+'_status']!='UNSURE']
        reached=[r for r in decided if r[m+'_status']=='ARRIVED']
        go=[r for r in decided if r[m+'_status']=='GO']
        sec=[r[m+'_seconds'] for r in rows]
        base[m]=dict(valid=len(valid),decided=len(decided),reached=len(reached),go=len(go),
                 failures=Counter(r[m+'_finish'] for r in rows if not r[m+'_valid']),
                 correct_arrivals=sum(r['at_goal'] for r in reached),incorrect_rejects=sum(r['at_goal'] for r in go),
                 successes_given_go=sum(r['native'] for r in go),
                 reached_native=describe(reached,'native'),go_native=describe(go,'native'),
                 seconds=mean(sec) if sec else None,median_seconds=median(sec) if sec else None,
                 tokens=sum(r[m+'_tokens'] for r in rows))
    return base


def main():
    w=Walker(ROOT)
    assets=Path(os.environ.get('VLN_RESOURCE_ROOT',ROOT.parents[2]/'resources'))/'assets/StreamVLN'
    tasks={str(x['episode_id']):x for x in json.load(gzip.open(assets/'r2r/val_unseen/val_unseen.json.gz'))['episodes']}
    rows=[]
    for e in raw(OUT/'launch.json')['ids']:
        if not all((OUT/f'{e}_{m}.json').is_file() for m in MODES):continue
        s,v=read_first(PREV/f'episode-{e}')
        a=s['outcomes']['A']
        t=v['frame']
        loc=w.replay(tasks[e],a['actions'],a)[t]
        goal=w.geodesic(loc)
        d=project(loc,tasks[e]['reference_path'])[0]
        pending=v['data']['pending']
        assert a['actions'][t]==pending[0] and max(v['frames'])==t
        r=dict(eid=e,scene=a['scene'],seed=100,t=t,native=a['success'],native_spl=a['spl'],
               pending=pending,stop=int(pending[0]=='S'),old=v['answer']['decision'],
               goal=goal,at_goal=int(goal<3.),distance=d,off=int(d>1.))
        for m in MODES:
            ans=raw(OUT/f'{e}_{m}.json')
            assert ans['frames']==v['frames'] and ans['mode']==m
            fields=ans['answer'] or {}
            r.update({m+'_'+k:v for k,v in dict(valid=ans['valid'],finish=ans['finish'],
                status=fields.get('status'),direction=fields.get('direction'),words=len(fields.get('route','').split()),
                evidence=fields.get('evidence'),seconds=ans['seconds'],tokens=ans['usage']['completion_tokens']).items()})
        rows.append(r)
    if not rows:return
    info=dict(all=summary(rows),stop=summary([r for r in rows if r['stop']]),
              moving=summary([r for r in rows if not r['stop']]),
              released=summary([r for r in rows if r['old']=='KEEP']))
    dest=HERE if len(rows)==20 else OUT
    dump(dest/'summary.json',info)
    table(dest/'paired.csv',rows)
    for k,v in info.items():
        print(k,v['n'],v['at_goal'],*(v[m]['valid'] for m in MODES),
              *((v[m]['reached'],v[m]['correct_arrivals'],v[m]['incorrect_rejects']) for m in MODES))


if __name__=='__main__':main()
