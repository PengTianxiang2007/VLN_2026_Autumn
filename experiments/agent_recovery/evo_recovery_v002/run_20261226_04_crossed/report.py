"""Within-route contrasts. The two anchors for one instruction form one experimental unit."""
from collections import Counter,defaultdict
from itertools import product
from pathlib import Path
import random
import sys
from statistics import mean

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
sys.path.insert(0,str(HERE.parent))
from paired import read,compare,describe,dump,table,compact

STAGES=('early','late')
LABELS=('original','early','late')


def gather():
    rows=[]
    for r in read(OUT/'anchors.json'):
        folder=OUT/'episodes'/('episode-'+r['eid'])
        if not (folder/'scored.json').is_file():continue
        s=read(folder/'scored.json')
        assert (s['eid'],s['seed'],s['scene'],s['source'])==(r['eid'],100,r['scene'],r['src'])
        row=dict(eid=s['eid'],scene=s['scene'],seed=100,src=r['src'],native=s['native'],native_spl=s['native_spl'])
        for stage in STAGES:
            p=r['points'][stage]
            row.update({stage+'_'+k:p[k] for k in ['goal_dist','h','node','cut','node_error','heading_error']})
            for arm in LABELS:
                v=read(folder/stage/(arm+'.json'))
                assert v['success']==s['success'][stage][arm]
                assert v['episode_id']==r['eid'] and v['scene']==r['scene']
                assert 1<=len(v['actions'])<=500-p['h']
                assert abs(v['point']['goal_dist']-p['goal_dist'])<.01 and v['point']['goal_dist']>=3
                if arm=='original':
                    base=v
                assert v['point']==base['point']
                k=stage+'_'+arm
                row[k]=v['success']
                row[k+'_spl']=v['spl']
                row[k+'_steps']=len(v['actions'])
                row[k+'_first']=''.join(a[0].upper() for a in v['initial'])
                row[k+'_seconds']=v['elapsed']
        for label,suffix in [('matched',['early','late']),('crossed',['late','early']),('full',['original','original'])]:
            for stat in ['','_spl']:
                row[label+stat]=mean(row[g+'_'+q+stat] for g,q in zip(STAGES,suffix))
        row['delta_sr']=row['matched']-row['crossed']
        row['delta_spl']=row['matched_spl']-row['crossed_spl']
        rows.append(row)
    assert len({r['eid'] for r in rows})==len(rows)
    return rows


def exact_signed(values):
    # Values are integer differences in successes (0, ±1, ±2) per route or scene.
    dist=Counter({0:1})
    for v in values:
        if not v:continue
        next_dist=Counter()
        for k,n in dist.items():
            next_dist[k+v]+=n
            next_dist[k-v]+=n
        dist=next_dist
    return sum(n for k,n in dist.items() if abs(k)>=abs(sum(values)))/sum(dist.values())


def crossover(rows,a,b):
    values=[int(round(2*(r[a]-r[b]))) for r in rows]
    by_scene=defaultdict(list)
    for r,d in zip(rows,values):by_scene[r['scene']].append(d)
    sc=[(sum(ds),len(ds)) for ds in by_scene.values()]
    def avg(q):return sum(v for v,n in q)/(2*sum(n for v,n in q))
    rng=random.Random(26012)
    boot=sorted(avg(rng.choices(sc,k=len(sc))) for _ in range(10000))
    return dict(n=len(rows),contrast=a+' - '+b,delta_sr=mean(values)/2,
                delta_spl=mean(r[a+'_spl']-r[b+'_spl'] for r in rows),
                wins=sum(x>0 for x in values),losses=sum(x<0 for x in values),ties=values.count(0),
                p_episode=exact_signed(values),p_scene=exact_signed([v for v,n in sc]),scenes=len(sc),
                scene_bootstrap95=[boot[249],boot[9749]] if len(sc)>1 else None)


def summary(rows):
    if not rows:return dict(n=0)
    out=dict(n=len(rows),native=describe(rows,'native'),primary=crossover(rows,'matched','crossed'),
             matched_vs_full=crossover(rows,'matched','full'))
    for label in ['matched','crossed','full']:
        # Each episode contributes two positions, never two independent units.
        out[label]=dict(n=len(rows)*2,success=int(2*sum(r[label] for r in rows)),
                        sr=mean(r[label] for r in rows),spl=mean(r[label+'_spl'] for r in rows))
    for stage,wrong in [('early','late'),('late','early')]:
        labels=[stage+'_'+a for a in LABELS]
        for k in labels:out[k]=describe(rows,k)
        good=stage+'_'+stage
        bad=stage+'_'+wrong
        out[stage+'_contrast']=compare(rows,bad,good)
        out[stage+'_vs_full']=compare(rows,stage+'_original',good)
        out[stage+'_first_changed']=sum(r[good+'_first']!=r[bad+'_first'] for r in rows)
    return out


def main():
    rows=gather()
    if not rows:print('0 scored');return
    dest=HERE if len(rows)==109 else OUT
    info={}
    groups={'all':rows,'open':[r for r in rows if r['src']=='open'],'extra':[r for r in rows if r['src']=='extra']}
    for name,group in groups.items():
        s=summary(group)
        info[name]=s
        if group:
            print(name,'routes',len(group),'native',compact(s['native']),
                  *[k+' '+compact(s[k]) for k in ('matched','crossed','full')])
    table(dest/'paired.csv',rows)
    dump(dest/'summary.json',info)


if __name__=='__main__':main()
