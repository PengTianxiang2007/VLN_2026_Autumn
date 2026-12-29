"""Report timing of each actually executed counterfactual and the original score."""
from report import CONDITIONS,RESTORED,OUT,HERE,ORACLE,BASE,spin,read,ARMS,table
rows=[]
for r in read(ORACLE/'matched.json'):
    e=r['eid']
    root=lambda x:x/'episodes'/('episode-'+e)
    s=read(root(OUT)/'scored.json')
    b=read(BASE/('episode-'+e)/'result.json')
    for st in CONDITIONS:
        for a in ARMS:
            label=st+'_'+a
            alias=s['alias'].get(label)
            f=root(RESTORED[a])/(a+'.json') if st=='restored' else root(OUT)/((alias or label)+'.json')
            v=read(f)
            n={'off':0,'heading':len(spin(r)),'restored':r['h']-r['t']}[st]
            assert v['episode_id']==b['episode_id']==e and b['seed']==s['seed']==100
            rows.append(dict(eid=e,seed=100,state=st,arm=a,alias=alias,takeovers=1,steps=n,
                trial_from_reset=v['elapsed'],since_takeover=None,since_takeover_recorded=False,
                native=b['success'],native_spl=b['spl'],selected=v['success'],selected_spl=v['spl'],
                sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None))
assert len(rows)==540
table(HERE/'timing.csv',rows)
