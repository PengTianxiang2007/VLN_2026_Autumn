"""Offline only. Join geometry and scores after the immutable handoff trials finish."""
from collections import defaultdict
import csv
import gzip
import itertools
import json
import math
import os
from pathlib import Path
from statistics import mean

from prepare import HERE, ROOT, OUT, BASE, read

ASSET = Path(os.environ.get('VLN_RESOURCE_ROOT',ROOT.parents[2]/'resources'))/'assets/StreamVLN/opennav100'

def project(p, path):
    best, arc = (float('inf'),0.),0.
    for a,b in zip(path,path[1:]):
        v=[r-l for l,r in zip(a,b)]
        length=math.dist(a,b)
        if not length: continue
        f=max(0,min(1,sum((q-x)*w for q,x,w in zip(p,a,v))/(length*length)))
        d=math.dist(p,[x+f*w for x,w in zip(a,v)])
        best=min(best,(d,arc+length*f))
        arc+=length
    assert math.isfinite(best[0])
    return best

def exact(w,l):
    n=w+l
    return min(1.,math.ldexp(sum(math.comb(n,i) for i in range(min(w,l)+1)),1-n))

def stats(rows,ctrl='original',method='residual'):
    if not rows: return dict(n=0)
    n=len(rows)
    out=dict(n=n)
    for label in ['native',ctrl,method]:
        s=sum(r[label] for r in rows)
        out[label]=dict(success=s,sr=s/n,spl=mean(r[label+'_spl'] for r in rows))
    dif=[r[method]-r[ctrl] for r in rows]
    scenes=defaultdict(list)
    for r,d in zip(rows,dif): scenes[r['scene']].append(d)
    win,loss=dif.count(1),dif.count(-1)
    scene_sums=[sum(ds) for ds in scenes.values() if sum(ds)]
    # Exact test for paired random signs with one shared sign per scene.
    exceed=sum(abs(sum(sign*v for sign,v in zip(signs,scene_sums)))>=abs(sum(dif))
               for signs in itertools.product((-1,1),repeat=len(scene_sums)))
    out.update(win=win,loss=loss,delta_sr=mean(dif),p_episode=exact(win,loss),
               p_scene=exceed/2**len(scene_sums),scene_count=len(scenes),
               mean_scene_delta=mean(mean(ds) for ds in scenes.values()))
    if ctrl!='native':
        local=[r for r in rows if r['goal_at_h']>=3]
        out['nonterminal']=len(local)
        for label in [ctrl,method]:
            out[label]['progress16']=sum(r[label+'_local'] for r in local)
    return out

def gather():
    task={str(ep['episode_id']):ep for ep in json.loads(gzip.open(ASSET/'rand100.json.gz').read())['episodes']}
    rows=[]
    for r in read(OUT/'prefixes.json'):
        e=r['eid']
        folder=OUT/r['src']/('episode-'+e)
        if not (folder/'scored.json').exists(): continue
        base=read(BASE/f'episode-{e}/result.json')
        assert (base['episode_id'],base['instruction'],base['scene'],base['mode'],base['seed'],base['budget'])==(
            e,r['original'],r['scene'],'native',100,500)
        row={k:r[k] for k in ['src','eid','scene','h','t']}
        row.update(native=base['success'],native_spl=base['spl'],ext=r['h']-r['t'],
                   pending_stop=int(r['discarded'][0]=='stop'),prior=len(r['earlier']))
        path=task[e]['reference_path']
        h=r['h']
        for label in ['original','residual','stale']:
            trial=read(folder/(label+'.json'))
            if 'ineligible' in trial:
                row['mismatch']=trial['ineligible']['frame']
                continue
            assert trial['episode_id']==e and trial['scene']==r['scene']
            xyz=trial['xyz']
            dh,sh=project(xyz[h],path)
            if label=='original':
                row.update(dt=project(xyz[r['t']],path)[0], dh=dh, sh=sh,
                           goal_at_h=math.dist(xyz[h],task[e]['goals'][0]['position']),
                           exact_rgb=trial['recorded']['exact'], rgb_mae=trial['recorded']['mae'])
            vals=[project(p,path) for p in xyz[h+1:h+17]]
            # Only the expert acts in this window. Termination is counted once.
            local=(any(d<=1 and s-sh>=1 for d,s in vals)
                   or (len(trial['actions'])<=16 and bool(trial['success'])))
            row[label]=trial['success']
            row[label+'_spl']=trial['spl']
            row[label+'_local']=int(local)
            row[label+'_steps']=len(trial['actions'])
            row[label+'_plan']=''.join(a[0].upper() for a in trial['initial'])
            row[label+'_d16'],row[label+'_s16']=vals[-1]
        rows.append(row)
    return rows

def main():
    rows=gather()
    out={}
    for source in ['direct','v2']:
        cohort=[r for r in rows if r['src']==source]
        assert len(cohort)==len(set(r['eid'] for r in cohort))
        valid=[r for r in cohort if 'stale' in r]
        info=dict(all=stats(cohort),versus_native=stats(cohort,'native'),
                  matched_stale=stats(valid,'stale'),restart_vs_stale=stats(valid,'stale','original'),
                  moving_stale=stats([r for r in valid if not r['pending_stop']],'stale'),
                  same_chunk=sum(r['original_plan']==r['residual_plan'] for r in cohort),
                  rgb_exact=sum(r['exact_rgb'] for r in cohort),
                  max_mae=max((r['rgb_mae'] for r in cohort),default=None))
        for d in (.75,1.,1.5):
            sub=[r for r in cohort if r['dh']<=d]
            info[f'near_{d}']=stats(sub)
            info[f'returned_{d}']=stats([r for r in sub if r['dt']>d])
        info['near_nonterminal']=stats([r for r in cohort if r['dh']<=1 and r['goal_at_h']>=3])
        out[source]=info
        print(source, json.dumps({k:info[k] for k in ['all','near_1.0','returned_1.0','rgb_exact','max_mae']}))
    if rows:
        keys=list(dict.fromkeys(k for r in rows for k in r))
        dest=HERE if len(rows)==74 else OUT
        with (dest/'paired.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,keys)
            w.writeheader()
            w.writerows(rows)
        (dest/'summary.json').write_text(json.dumps(out,indent=2)+'\n')

if __name__=='__main__':
    main()
