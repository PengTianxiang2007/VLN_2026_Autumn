"""Join the state controls to the original, strictly pose-matched diagnostic."""
from pathlib import Path
import math
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
ORACLE=OUT.parent/'run_20261226_03_oracle'
BASE=OUT.parent.parent/'evo_recovery_v001/run_20261218_native_repeat_01/round2'
sys.path.insert(0,str(HERE.parent))
from paired import read,compare,describe,dump,table,compact

SUGGESTED=set('11 70 116 140 166 330 403 513 643 348 755 781 176'.split())
ARMS=['original','residual','stale','flush','history','prefix','history_crop']


def collect():
    rows=[]
    for r in read(ORACLE/'matched.json'):
        eid=r['eid']
        f=[folder/'episodes'/('episode-'+eid) for folder in (ORACLE,OUT)]
        if any(not (x/'scored.json').is_file() for x in f):continue
        s=[read(x/'scored.json') for x in f]
        assert all(z['seed']==100 and z['eid']==eid for z in s)
        base=read(BASE/f'episode-{eid}/result.json')
        assert (base['episode_id'],base['seed'],base['scene'],base['instruction'])==(eid,100,r['scene'],r['original'])
        row={k:r[k] for k in ['eid','scene','h','t','dh','sh','goal_dist','cut']}
        row.update(seed=100,native=base['success'],native_spl=base['spl'],initial=int(eid in SUGGESTED),
                   moving=int(r['goal_dist']>=3),pending_stop=int(r['discarded'][0]=='stop'),
                   pending=len(r['discarded']),short=int(r['t']<8))
        for i,arm in enumerate(ARMS):
            j=int(i>=3)
            q=read(f[j]/(s[j]['alias'].get(arm,arm)+'.json'))
            if 'ineligible' in q:
                assert arm in ('stale','flush')
                row[arm+'_mismatch']=q['ineligible']['frame']
                continue
            if arm=='original':ref=q
            assert q['episode_id']==eid and q['scene']==r['scene']
            assert q['success']==s[j]['success'][arm]
            assert q['xyz'][:r['h']+1]==ref['xyz'][:r['h']+1]
            assert q['point']['xyzw']==ref['point']['xyzw']
            if arm not in ('flush','stale'):assert q['point']['rng']==ref['point']['rng']
            if arm=='history':
                row.update(rgb=int(q['point']['rgb']==ref['point']['rgb']),
                           depth=int(q['point']['depth']==ref['point']['depth']))
            row[arm]=q['success']
            row[arm+'_spl']=q['spl']
            row[arm+'_first']=''.join(a[0].upper() for a in q['initial'])
            row[arm+'_steps']=len(q['actions'])
            if arm=='flush':row['boundary_trim']=q.get('boundary_trim',0)
        rows.append(row)
    return rows


def aggregate(rows):
    if not rows:return dict(n=0)
    out=dict(n=len(rows),native=describe(rows,'native'))
    for arm in ARMS:out[arm]=describe([r for r in rows if arm in r],arm)
    for a,b in [('flush','stale'),('original','history'),('history','prefix'),('original','flush'),
                ('history','flush'),('history','history_crop'),('residual','history_crop')]:
        group=[r for r in rows if a in r and b in r]
        out[b+'_vs_'+a]=compare(group,a,b,ci=True)
    return out


def main():
    rows=collect()
    if not rows:print('0/60');return
    exact=[r for r in rows if r['rgb'] and r['depth']]
    groups={'all':rows,'exact':exact,'moving':[r for r in exact if r['moving']],
            'initial':[r for r in exact if r['initial']],'later':[r for r in exact if not r['initial']],
            'moving_later':[r for r in exact if not r['initial'] and r['moving']],
            'crop_moving':[r for r in exact if r['moving'] and r['cut']],
            'distinct':[r for r in exact if not r['short']],
            'no_trim':[r for r in exact if not r.get('boundary_trim')]}
    info={k:aggregate(q) for k,q in groups.items()}
    dest=HERE if len(rows)==60 else OUT
    dump(dest/'summary.json',info)
    table(dest/'paired.csv',rows)
    for k in ('all','moving','later'):
        if groups[k]:
            print(k,*(a+' '+compact(info[k][a]) for a in ['native','stale','flush','original','history','prefix']))
    print('exact',len(exact),'of',len(rows))


if __name__=='__main__':main()
