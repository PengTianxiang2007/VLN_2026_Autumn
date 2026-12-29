"""Replay only the motion channel. Inspect where the executed angles can alter the rule."""
from collections import Counter
import csv
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
Y=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
sys.path[:0]=[str(ROOT),str(BASE)]
from core.evo_turnback.arc import EPS,GRID,empty,experience,stop_turn,threshold,update,bearing
from core.evo_continuation.episode import hash_json
from paired import read,dump,table


def folder(n):
    d,=BASE.glob('run_*_'+str(n)+'_*')
    return d


def contributions(alpha,label):
    return [int(label!='unknown' and alpha+EPS<d) for d in GRID]


def evaluate(n):
    assert n in (28,35)
    d=Y/folder(n).name
    with (folder(28 if n==28 else 34)/'partition.csv').open() as f:
        ordered=list(csv.DictReader(f))[:183 if n==28 else 1536]
    assert len(ordered)==(183 if n==28 else 1536)
    assert read(d/'G0.json')==empty()
    state=empty()
    summary,rows,scores=[],[],[]
    for k in range(4):
        tasks=[r for r in ordered if int(r['block'])==k]
        operating=threshold(state)
        events=[]
        effective=[]
        for meta in tasks:
            p=d/f'round{k}'/('episode-'+meta['eid'])
            event=read(p/'actions_only.json')
            if event is None:continue
            assert set(event)=={'correction','after'}
            lock=read(p/'commit.json')
            full=lock['whole']
            cmd=stop_turn(full,operating)
            assert lock['policy']==hash_json(state) and cmd==lock['plan']==event['correction']
            events.append(experience(**event))
            a,y=events[-1]
            angle_possible=None
            if a is not None:
                angle_possible=max(bearing(full[:j]) for j in range(full.rindex('F')+1,len(full)+1))
                assert a+EPS>=operating or angle_possible+EPS<operating
            row=dict(study=n,batch=k+1,eid=meta['eid'],seed=100,scene=meta['scene'],operating=operating,
                     angle=a,max_angle=angle_possible,outcome=y,moves=len(cmd),
                     below=int(a is not None and a+EPS<operating),labelled=int(y!='unknown'),
                     lower_touched=contributions(a,y)[GRID.index(operating)],
                     distinct_plans=len({stop_turn(full,u) for u in GRID}))
            effective.append((row,full,cmd))
            rows.append(row)
        new=update(state,events)
        assert new==read(d/f'G{k+1}.json')
        nxt=threshold(new)
        count=Counter(label for a,label in events)
        low=sum(q['lower_touched'] for q,_,_ in effective)
        if not low:
            assert state[:GRID.index(operating)]==new[:GRID.index(operating)]
            assert nxt>=operating
        for idx,u in enumerate(GRID):
            scores.append(dict(study=n,batch=k+1,operating=operating,threshold=u,
                before=([0]+state)[idx],after=([0]+new)[idx],winner=int(u==nxt),
                support=sum(contributions(a,y)[idx] for a,y in events),
                action_diff=sum(stop_turn(full,u)!=cmd for _,full,cmd in effective)))
        line=dict(study=n,batch=k+1,operating=operating,next=nxt,tasks=len(tasks),moves=len(events),
            revisit=count['revisit'],away=count['away'],unknown=count['unknown'],
            below=sum(q['below'] for q,_,_ in effective),informative_below=low,
            min_observed=min((a for a,y in events if y!='unknown'),default=None),
            at_rule=sum(y!='unknown' and abs(a-operating)<=EPS for a,y in events),
            do_anything=sum(r['distinct_plans']>1 for r,_,_ in effective))
        summary.append(line)
        print(n,k+1,operating,'to',nxt,len(events),'updates',len(events)-count['unknown'],
              'below',low,'on',line['at_rule'],'physical choices',line['do_anything'],flush=True)
        state=new
    return summary,rows,scores


if __name__=='__main__':
    first=evaluate(28)
    second=evaluate(35)
    for i,label in enumerate(('blocks','actions','scores')):
        table(HERE/('support_'+label+'.csv'),first[i]+second[i])
    dump(HERE/'support.json',dict(development=first[0],training=second[0]))
