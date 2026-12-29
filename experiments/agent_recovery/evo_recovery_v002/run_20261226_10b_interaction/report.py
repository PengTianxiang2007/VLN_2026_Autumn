import math
"""Paired interaction estimates for handback and physical state."""
import importlib.util
from run import HERE,OUT,ORACLE,BASE,read,ARMS,STATES,sample_before,spin
from paired import compact,compare,describe,dump,table

spec=importlib.util.spec_from_file_location('crossed',HERE.parent/'run_20261226_04_crossed/report.py')
crossed=importlib.util.module_from_spec(spec)
spec.loader.exec_module(crossed)
RESTORED={'original':ORACLE,'prefix':OUT.parent/'run_20261226_06b_state','repeat':OUT.parent/'run_20261226_08_placebo'}
CONDITIONS=STATES+('restored',)


def collect():
    rows=[]
    for r in read(ORACLE/'matched.json'):
        eid=r['eid']
        folder=lambda p:p/f'episodes/episode-{eid}'
        if not all((folder(x)/'scored.json').is_file() for x in (OUT,*RESTORED.values())):continue
        s=read(folder(OUT)/'scored.json')
        assert (s['eid'],s['seed'])==(eid,100)
        native=read(BASE/f'episode-{eid}/result.json')
        assert (native['episode_id'],native['seed'],native['scene'],native['instruction'])==(eid,100,r['scene'],r['original'])
        row={k:r[k] for k in ('eid','scene','t','h','dt','dh','goal_dist')}
        row.update(seed=100,turn_steps=len(spin(r)),moving=int(r['goal_dist']>=3.),
                   native=native['success'],native_spl=native['spl'],capped=0)
        for st in CONDITIONS:
            for a in ARMS:
                k=st+'_'+a
                if st=='restored':
                    path=folder(RESTORED[a])
                    q=read(path/(a+'.json'))
                    assert q['success']==read(path/'scored.json')['success'][a]
                    if a=='prefix':assert q['frames']==sample_before(r['t'])+[r['h']]
                    if a=='repeat':assert q['frame_hashes']==[q['point']['rgb']]*8
                    h=r['h']
                else:
                    q=read(folder(OUT)/(s['alias'].get(k,k)+'.json'))
                    assert q['success']==s['success'][k]
                    h=q['h']
                if a=='original':
                    reference=q
                    row[st+'_goal']=q['point']['goal_dist']
                if st=='off' and a=='original':base=q
                if st=='heading' and a=='original':
                    row['turn_drift_m']=max(math.dist(q['xyz'][r['t']],p) for p in q['xyz'][r['t']:h+1])
                    assert row['turn_drift_m']<1e-5
                assert q['point']==reference['point']
                assert q['xyz'][:h+1]==reference['xyz'][:h+1]
                assert q['xyz'][:r['t']+1]==base['xyz'][:r['t']+1]
                assert q['point']['rng']==base['point']['rng']
                assert (q['episode_id'],q['scene'])==(eid,r['scene'])
                if st!='restored':
                    assert q['slots']==sample_before(r['t']) and q['prefix_hashes']==base['prefix_hashes']
                row[k]=q['success']
                row[k+'_spl']=q['spl']
                row[k+'_first']=''.join(x[0].upper() for x in q['initial'])
                row[k+'_steps']=h+len(q['actions'])
                row['capped']|=int(row[k+'_steps']>=500)
            for a in ('original','repeat'):
                for metric in ('','_spl'):
                    row[st+'_gain_'+a+metric]=row[st+'_prefix'+metric]-row[st+'_'+a+metric]
        assert abs(row['off_goal']-row['heading_goal'])<.001
        rows.append(row)
    return rows


def aggregate(rows):
    if not rows:return dict(n=0)
    out=dict(n=len(rows),native=describe(rows,'native'),capped=sum(r['capped'] for r in rows))
    for st in CONDITIONS:
        for arm in ARMS:
            k=st+'_'+arm
            out[k]=describe(rows,k)
            if arm!='prefix':out[st+'_vs_'+arm]=compare(rows,k,st+'_prefix')
    for ctrl in ('original','repeat'):
        for a,b in [('restored','off'),('restored','heading'),('heading','off')]:
            k=f'{a}_minus_{b}_vs_{ctrl}'
            out[k]=crossed.crossover(rows,a+'_gain_'+ctrl,b+'_gain_'+ctrl)
    return out


def main():
    rows=collect()
    if not rows:print('0/60');return
    moving=[r for r in rows if r['moving']]
    groups={'all':rows,'moving':moving,'both_away':[r for r in moving if r['off_goal']>=3.],
            'uncapped':[r for r in moving if not r['capped']],
            'turned':[r for r in moving if r['turn_steps']]}
    dest=HERE if len(rows)==60 else OUT
    info={k:aggregate(v) for k,v in groups.items()}
    for k in ('moving','all'):
        d=info[k]
        if d['n']:
            print(k,compact(d['native']))
            for st in CONDITIONS:print(st,*(a+' '+compact(d[st+'_'+a]) for a in ARMS))
            print(d['restored_minus_off_vs_original'])
    dump(dest/'summary.json',info)
    table(dest/'paired.csv',rows)


if __name__=='__main__':main()
