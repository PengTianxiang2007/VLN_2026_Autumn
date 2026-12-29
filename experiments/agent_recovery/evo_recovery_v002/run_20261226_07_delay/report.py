"""Pair different history exposures, with and without the suspended queue."""
from prepare_delay import HERE,ROOT,OUT,BASE
from paired import read,compare,describe,dump,table,compact

ARMS=('reset','early_fresh','late_fresh','early_keep','late_keep')


def gather():
    rows=[]
    for r in read(OUT/'delayed.json'):
        eid=r['eid']
        folder=OUT/'episodes'/('episode-'+eid)
        if not (folder/'scored.json').is_file():continue
        s=read(folder/'scored.json')
        b=read(BASE/f'episode-{eid}/result.json')
        assert (s['eid'],s['seed'],b['episode_id'],b['seed'],b['instruction'],b['scene'])==(
            eid,100,eid,100,r['original'],r['scene'])
        row={k:r[k] for k in ['eid','scene','early','late','h','moves','dl','dh','goal_dist','changed_block','pending_stop']}
        row.update(seed=100,native=b['success'],native_spl=b['spl'])
        for name in ARMS:
            v=read(folder/(name+'.json'))
            if 'ineligible' in v:
                row[name+'_mismatch']=v['ineligible']['frame']
                continue
            assert v['episode_id']==eid and v['success']==s['success'][name]
            row[name]=v['success']
            row[name+'_spl']=v['spl']
            row[name+'_steps']=len(v['actions'])
            row[name+'_trim']=v['boundary_trim']
            row[name+'_first']=''.join(a[0].upper() for a in v['initial'])
        rows.append(row)
    return rows


def summary(rows):
    valid=[r for r in rows if all(a in r for a in ARMS)]
    if not valid:return dict(n=len(rows),matched=0)
    out=dict(n=len(rows),matched=len(valid))
    for name in ('native',*ARMS):out[name]=describe(valid,name)
    for a,b in [('late_fresh','early_fresh'),('late_keep','early_keep'),('early_fresh','early_keep'),
                ('late_fresh','late_keep'),('reset','early_fresh'),('reset','late_fresh')]:
        out[b+'_vs_'+a]=compare(valid,a,b,ci=True)
    return out


def main():
    rows=gather()
    if not rows:print('0/40');return
    dest=HERE if len(rows)==40 else OUT
    active=[r for r in rows if r['dl']>1]
    result=dict(all=summary(rows),off=summary(active),crossed=summary([r for r in active if r['changed_block']]),
                within=summary([r for r in active if not r['changed_block']]),
                moving=summary([r for r in active if not r['pending_stop']]))
    for name in ('all','off'):
        s=result[name]
        if s['matched']:print(name,*(k+' '+compact(s[k]) for k in ('native',*ARMS)))
    table(dest/'paired.csv',rows)
    dump(dest/'summary.json',result)


if __name__=='__main__':main()
