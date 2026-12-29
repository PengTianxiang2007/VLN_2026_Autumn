"""Audit the text pointer and the selected outcome. No inference or policy-side dependency."""
import argparse
import ast
from bisect import bisect_right
from collections import Counter,defaultdict
from pathlib import Path
from statistics import mean
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
base=HERE.parent
def section(idx):
    d,=base.glob(f'run_20261226_{idx}_*')
    return d
sys.path[:0]=[str(ROOT),str(base),str(section('17')),str(section('04')),str(section('19'))]
from run import groups,path,read,checkpoint,OUT
from core.evo_bridge.memory import WORD,locate
from paired import project,dump,table,describe
from geometry import Walker
from subgoal import source,marks,target,score
from anchors import offsets


def align(ep,fg):
    m=marks(ep,fg)
    if not m:return 'bad_intervals',None
    _,arc=m
    g=fg[ep['trajectory_id']]
    text=ep['instruction']['instruction_text']
    index=g['instructions'].index(text)
    spans=g['chunk_view'][index]
    chunks=ast.literal_eval(g['new_instructions'])[index]
    if len(chunks)!=len(spans) or not all(chunks):return 'chunks',None
    try:chars=offsets(text,chunks)
    except ValueError:return 'lemma',None
    if chars is None:return 'word_count',None
    starts=[w.start() for w in WORD.finditer(text)]
    if not all(j in starts for j in chars):return 'token',None
    return 'ok',[(arc[l-1],arc[r-1],starts.index(c)) for (l,r),c in zip(spans,chars)]


def check(plan,point,ep,spans):
    d,u=project(point,ep['reference_path'])
    pred=plan['word']
    assert pred==locate(ep['instruction']['instruction_text'],plan['sub'])[0]
    interval=label=exact=inside=truth=None
    if spans:
        active=[j for j,(a,b,w) in enumerate(spans) if a<u<b]
        if d<=1 and len(active)==1:
            j,=active
            a,b,word=spans[j]
            if min(u-a,b-u)>.25:
                truth=j
                label=word
        if pred is not None:
            interval=bisect_right([q[-1] for q in spans],pred)-1
            assert interval>=0
    if truth is not None:
        exact=int(label==pred)
        inside=int(interval==truth)
    return dict(t=plan['t'],d=d,arc=u,alarm=int(plan['alarm']),valid=int(plan['valid']),word=pred,
                chunk=interval,gold=truth,gold_word=label,exact=exact,inside=inside)


def handback(w,ep,fg,s,xyz,meta):
    o=s['outcomes'][s['choice']]
    h=o['handback']
    assert h==s['steps']+o['moves']
    d,u=project(xyz[h],ep['reference_path'])
    geo=w.geodesic(xyz[h])
    proj=[project(p,ep['reference_path']) for p in xyz[h+1:h+17]]
    advance=int(any(b<=1. and a-u>=1. for b,a in proj) or (len(xyz)-h-1<=16 and o['success']))
    sub=dict(meta,h=h,d_h=d,goal_h=geo,arm=s['choice'],feedback=o['feedback'],moves=o['moves'],
             resume16=advance,terminal=o['success'],terminal_spl=o['spl'])
    z=target(ep,fg,xyz[h],None) if d<=1 and geo>=3 else dict(status='off' if d>1 else 'close')
    sub.update(z)
    res=dict(o,xyz=xyz,actions=o['actions'][h:])
    score(sub,ep,h,z,'terminal',res)
    return sub


def collect(w,ep,fg,s):
    status,spans=align(ep,fg)
    meta=dict(eid=s['eid'],block=s['block'],seed=100,scene=s['outcomes']['A']['scene'],mapping=status)
    a=s['outcomes']['A']
    out=s['outcomes'][s['choice']]
    assert out['actions'].startswith(s['prefix_actions']) and a['actions'].startswith(s['prefix_actions'])
    xyz=w.replay(ep,out['actions'],out)
    data=[]
    last=None
    for plan in s['checks']:
        t=plan['t']
        assert t<=s['steps'] and (not data or data[-1]['t']<t)
        q=dict(meta,**check(plan,xyz[t],ep,spans))
        if q['alarm'] and q['d']>1 and last and t-last['t']<=64:
            q['last_valid']=last['gold']
            q['last_age']=t-last['t']
            if q['chunk'] is not None:q['last_diff']=q['chunk']-last['gold']
        data.append(q)
        if q['gold'] is not None:last=q
    assert sum(row['alarm'] for row in data)==int(s['context'] is not None)
    alarm=handback(w,ep,fg,s,xyz,meta) if s['context'] else None
    info=dict(meta,native=a['success'],native_spl=a['spl'],online=out['success'],online_spl=out['spl'])
    return info,data,alarm


def distribution(rows):
    valid=[q for q in rows if q['gold'] is not None]
    localized=[q for q in valid if q['chunk'] is not None]
    groups=defaultdict(list)
    for q in valid:groups[q['eid']].append(q['inside'])
    return dict(views=len(rows),episodes=len({q['eid'] for q in rows}),
         answers=sum(q['valid'] for q in rows),unique=sum(q['word'] is not None for q in rows),
         mapped=sum(q['mapping']=='ok' for q in rows),on_path=sum(q['d']<=1 for q in rows),
         eligible=len(valid),eligible_episodes=len(groups),localized=len(localized),
         correct_word=sum(q['exact'] for q in valid),correct_segment=sum(q['inside'] for q in valid),
         always_first=sum(q['gold']==0 for q in valid),
         macro_segment=mean(mean(v) for v in groups.values()) if groups else None,
         macro_first=mean(mean(q['gold']==0 for q in valid if q['eid']==e) for e in groups) if groups else None,
         ahead=sum(q['chunk']>q['gold'] for q in localized),behind=sum(q['chunk']<q['gold'] for q in localized))


def summary(info,views,arms):
    alarm=[v for v in views if v['alarm']]
    off=[q for q in alarm if q['d']>1]
    recent=[q for q in off if q.get('last_diff') is not None]
    post=[q for q in arms if 'target' in q]
    def counts(rr,key):return Counter(x['feedback']+'_'+str(x[key]) for x in rr)
    return dict(n=len(info),alignment=Counter(x['mapping'] for x in info),
        native=describe(info,'native'),online=describe(info,'online'),overall=distribution(views),
        alarm=distribution(alarm),normal=distribution([q for q in views if not q['alarm']]),
        off_alerts=len(off),recent=sum('last_valid' in q for q in off),matched=len(recent),
        previous_difference=Counter(str(q['last_diff']) for q in recent),
        handback=Counter(q['status'] for q in arms),terminal=counts(arms,'terminal'),
        resume16=counts(arms,'resume16'),subgoal32=counts(post,'terminal_32'),post_terminal=counts(post,'terminal'))


def main():
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['development','full'])
    mode=p.parse_args().mode
    blocks=groups()[:2 if mode=='development' else 5]
    assert checkpoint(2).is_file()
    assert all((path(k,e)/'scored.json').is_file() for k,ids in enumerate(blocks) for e in ids)
    for f in ('local','terminal'):
        assert (OUT.parent/section('18').name/f/'published.json').is_file()
    info,views,arms=[],[],[]
    db,fg=source()
    w=Walker(ROOT)
    for k,ids in enumerate(blocks):
        for e in ids:
            s=read(path(k,e)/'scored.json')
            assert e==s['eid'] and s['seed']==100
            x,y,z=collect(w,db[e],fg,s)
            info.append(x)
            views.extend(y)
            if z:arms.append(z)
    dest=HERE if mode=='full' else OUT.parent/HERE.name
    dest.mkdir(exist_ok=True,parents=True)
    tables={}
    for key,phases in [('development',('first','second')),('open',('open',)),('transfer',('transfer','holdout'))]:
        args=[[q for q in rr if q['block'] in phases] for rr in (info,views,arms)]
        if args[0]:
            tables[key]=summary(*args)
            print(key,tables[key]['overall'],tables[key]['handback'])
    for file,rr in [('episodes',info),('observations',views),('handback',arms)]:table(dest/(file+'.csv'),rr)
    dump(dest/'summary.json',tables)

if __name__=='__main__':main()
