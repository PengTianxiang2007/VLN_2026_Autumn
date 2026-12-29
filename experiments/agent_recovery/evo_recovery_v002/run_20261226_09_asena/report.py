"""Report ASENA outcomes using only scored intervention rows."""
from prepare_asena import HERE, OUT, BASE
from paired import read,compare,describe,dump,table,compact
from run import ARMS,sources


def collect():
    rows=[]
    for r in read(OUT/'matched.json'):
        eid=r['eid']
        folder=OUT/f'episodes/episode-{eid}'
        if not (folder/'scored.json').is_file():continue
        s=read(folder/'scored.json')
        assert s['seed']==100 and s['eid']==eid
        b=read(BASE/f'episode-{eid}/result.json')
        assert (b['episode_id'],b['seed'],b['scene'],b['instruction'],b['expert'])==(eid,100,r['scene'],r['original'],'asenavln')
        row={k:r[k] for k in ['eid','scene','h','t','dh','sh','goal_dist','cut']}
        row.update(seed=100,native=b['success'],native_spl=b['spl'],moving=int(r['goal_dist']>=3),
                   pending_stop=int(r['discarded'][0]=='stop'),pending=len(r['discarded']))
        for arm in ARMS:
            q=read(folder/(s['alias'].get(arm,arm)+'.json'))
            if 'ineligible' in q:
                assert arm=='stale'
                row[arm+'_mismatch']=q['ineligible']['frame']
                continue
            if arm=='original':
                ref=q
                row['old_rgb']=int(q['old_rgb'])
            assert q['episode_id']==eid and q['scene']==r['scene']
            assert q['success']==s['success'][arm]
            assert q['xyz'][:r['h']+1]==ref['xyz'][:r['h']+1] and q['point']==ref['point']
            if arm in ('history','repeat','reverse'):
                if arm=='history':slots=q['inputs'][0]['slots']
                assert q['inputs'][0]['slots']==slots and slots[-1]==r['h']
                assert all(v['sources']==sources(v['slots'],r['h'],arm) for v in q['inputs'])
            row[arm]=q['success']
            row[arm+'_spl']=q['spl']
            row[arm+'_first']=''.join(a[0].upper() for a in q['initial'])
            row[arm+'_steps']=len(q['actions'])
        rows.append(row)
    return rows


def aggregate(rows):
    if not rows:return dict(n=0)
    out=dict(n=len(rows),native=describe(rows,'native'))
    for arm in ARMS:out[arm]=describe([r for r in rows if arm in r],arm)
    for a,b in [('original','history'),('original','residual'),('original','repeat'),
                ('repeat','history'),('reverse','history'),('stale','history'),('original','stale')]:
        group=[r for r in rows if a in r and b in r]
        out[b+'_vs_'+a]=compare(group,a,b,ci=True)
    return out


def main():
    rows=collect()
    if not rows:print('0/34');return
    groups={'all':rows,'moving':[r for r in rows if r['moving']],
            'terminal':[r for r in rows if not r['moving']],
            'crop_moving':[r for r in rows if r['moving'] and r['cut']]}
    info={k:aggregate(q) for k,q in groups.items()}
    dest=HERE if len(rows)==34 else OUT
    dump(dest/'summary.json',info)
    table(dest/'paired.csv',rows)
    for k in ('all','moving'):
        if groups[k]:
            print(k,*(a+' '+compact(info[k][a]) for a in ('native',*ARMS)))
    print('old_rgb',sum(r['old_rgb'] for r in rows),'of',len(rows))


if __name__=='__main__':main()
