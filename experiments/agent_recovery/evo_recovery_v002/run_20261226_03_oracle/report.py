"""Paired outcome report for the pre-registered recovery diagnostic."""
import gzip
import os
from pathlib import Path
from statistics import mean
import sys
from prepare import HERE,ROOT,OUT,BASE
sys.path.insert(0,str(HERE.parent))
from paired import read,project,describe,compare,table,dump,compact

ASSETS=Path(os.environ.get('VLN_RESOURCE_ROOT',ROOT.parents[2]/'resources'))/'assets/StreamVLN'
ARMS=('original','residual','overshoot','stale')


def gather(out,base,tasks):
    data=read(out/'matched.json')
    rows=[]
    for r in data:
        eid=r['eid']
        path=tasks[eid]['reference_path']
        folder=out/'episodes'/('episode-'+eid)
        if not (folder/'scored.json').exists():continue
        b=read(base/f'episode-{eid}/result.json')
        assert (b['episode_id'],b['instruction'],b['scene'],b['mode'],b['seed'],b['budget'])==(
            eid,r['original'],r['scene'],'native',100,500)
        result=read(folder/'scored.json')
        assert result['eid']==eid and result['seed']==100
        row={k:r[k] for k in ['eid','scene','t','h','moves','dt','st','dh','sh','goal_dist','heading_error',
                            'chunks','cut','conservative']}
        h,t=r['h'],r['t']
        row.update(seed=100,native=b['success'],native_spl=b['spl'],gpu=result['gpu'],
                   moving=int(r['goal_dist']>=3),pending_stop=int(r['discarded'][0]=='stop'),
                   extra_cut=int(r['overshoot']!=r['residual']),reused=' '.join(result['alias']))
        for arm in ARMS:
            source=result['alias'].get(arm,arm)
            if source!=arm:assert r[arm]==r[source]
            v=read(folder/(source+'.json'))
            if 'ineligible' in v:
                assert arm=='stale'
                row['mismatch']=v['ineligible']['frame']
                continue
            assert result['success'][arm]==v['success'] and v['episode_id']==eid
            assert 1<=len(v['actions'])<=500-h and v['scene']==r['scene']
            xyz=v['xyz']
            assert len(xyz)==len(v['actions'])+h+1
            dh,sh=project(xyz[h],path)
            if arm=='original':
                assert abs(dh-r['dh'])<.002 and abs(sh-r['sh'])<.002 and dh<=.5
                if 'dt' in r:assert abs(project(xyz[t],path)[0]-r['dt'])<.002
            vals=[project(p,path) for p in xyz[h+1:]]
            window=vals[:16]
            stop=len(v['actions'])<=16 and bool(v['success'])
            local=any(d<=1 and s-sh>=1 for d,s in window) or stop
            row[arm]=v['success']
            row[arm+'_spl']=v['spl']
            row[arm+'_local']=int(local)
            row[arm+'_left16']=int(any(d>1 for d,s in window))
            row[arm+'_left']=int(any(d>1 for d,s in vals))
            row[arm+'_s16']=window[-1][1]-sh
            row[arm+'_d16']=window[-1][0]
            row[arm+'_steps']=len(v['actions'])
            row[arm+'_plan']=''.join(a[0].upper() for a in v['initial'])
            row[arm+'_seconds']=v['elapsed']
        rows.append(row)
    return rows


def summary(rows):
    if not rows:return dict(n=0)
    valid=[r for r in rows if 'stale' in r]
    over=[r for r in rows if r['extra_cut']]
    out=dict(n=len(rows),native=describe(rows,'native'),
             changed=sum(r['cut']>0 for r in rows),same_first_plan=sum(
                 r['original_plan']==r['residual_plan'] for r in rows),
             primary=compare(rows,'original','residual',ci=True),
             vs_native=compare(rows,'native','residual'),
             restart_vs_stale=compare(valid,'stale','original'),
             residual_vs_stale=compare(valid,'stale','residual'),
             residual_vs_overshoot=compare(over,'overshoot','residual'))
    for a in ARMS:
        rs=valid if a=='stale' else rows
        sub=[r for r in rs if r['moving']]
        out[a]=dict(describe(rs,a),nonterminal=len(sub),
                    local16=sum(r[a+'_local'] for r in sub),left16=sum(r[a+'_left16'] for r in sub),
                    left=sum(r[a+'_left'] for r in sub),steps=mean(r[a+'_steps'] for r in rs) if rs else None)
    return out


def analyze(rows,total,here=HERE,out=OUT):
    moving=[r for r in rows if r['moving']]
    result={k:summary(q) for k,q in [
        ('all',rows),('still_walking',moving),('goal_zone',[r for r in rows if not r['moving']]),
        ('changed',[r for r in rows if r['cut']]),('moving_changed',[r for r in moving if r['cut']]),
        ('moving_unchanged',[r for r in moving if not r['cut']]),
        ('moving_changed_stable',[r for r in moving if r['cut'] and r['cut']==r['conservative']]),
        ('moving_pending',[r for r in moving if not r['pending_stop']])]}
    if rows:
        dest=here if len(rows)==total else out
        table(dest/'paired.csv',rows)
        dump(dest/'summary.json',result)
        for name in ('all','still_walking','moving_changed'):
            s=result[name]
            if s['n']:print(name,' '.join(a+' '+compact(s[a]) for a in ('native','original','residual','overshoot','stale')))
    print('scored',len(rows),'of',total)


if __name__=='__main__':
    import json
    tasks={str(e['episode_id']):e for e in json.loads(gzip.open(ASSETS/'opennav100/rand100.json.gz').read())['episodes']}
    analyze(gather(OUT,BASE,tasks),60)
