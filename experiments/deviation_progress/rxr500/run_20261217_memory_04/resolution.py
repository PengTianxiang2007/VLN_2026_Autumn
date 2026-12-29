"""Late uncertainty is tested with the same frame at two temporal scales, no margin thresholds."""
from pilot_results import decisions,previous,load
from report import save,HERE,OUT,score
from statistics import mean

def assess(policy,location,ask):
    if policy=='M119':return location in ('substantial','incompatible')
    if location=='nearby':return False
    if policy in ('M142','M143') and location=='incompatible':return True
    assert policy in ('M142','M143','M144','M145')
    return ask('M39' if policy in ('M142','M144') else 'M13-simple')=='No'

def compare(name,sources,policies):
    ledger=[]
    presampled=decisions(['dev','screen','larger'],['M119'],'confirm')['M119']
    for source in sources:
        main=[x for p in source[1] for x in score(p,source[0])]
        assert len(main)==len(presampled)
        for i,(r,a) in enumerate(zip(main,presampled)):
            assert r['key']==a['key'] and r['success']==a['success']
            k=a['key']
            for probe in ('pilot','confirm'):
                if a['eligible']:
                    z=(load(OUT/('pilot-radius_'+a['phase'])/(k+'.json')) if probe=='pilot' else previous('M119','confirm',k)[-1])
                    loc=z['answer']['assessment']
                else:loc=None
                for policy in policies:
                    paid=[]
                    def ask(v):
                        paid.append(v)
                        t=previous(v,'confirm',k)[-1]
                        assert t['ids'][-1]==z['frames'][-1]==r['actions']
                        return t['answer']
                    end=bool(loc and assess(policy,loc,ask))
                    row=dict(transit=source[0],probe=probe,version=policy,key=k,expert=r['expert'],success=r['success'],
                        spl=r['spl'],assessment=loc,extra=len(paid),calls=r['calls']+len(paid),terminal=int(end),
                        alarm=int(bool(r['early'] or end)),early=r['early'])
                    ledger.append(row)
    save(OUT/('resolution_'+name+'_rows.csv'),ledger)
    summary=[]
    for v,q,p in dict.fromkeys((r['transit'],r['probe'],r['version']) for r in ledger):
        for exp in ('all','asena','streamvln'):
            group=[r for r in ledger if (r['transit'],r['probe'],r['version'])==(v,q,p) and exp in ('all',r['expert'])]
            x=dict(transit=v,probe=q,policy=p,expert=exp,n=len(group),success=sum(r['success'] for r in group),
                   spl=round(mean(r['spl'] for r in group),6),calls=sum(r['calls'] for r in group),extra=sum(r['extra'] for r in group))
            for side,kind in enumerate(('hit','alert')):
                for attr in ('early','terminal','alarm'):
                    x[attr+'_'+kind]=sum(r[attr] for r in group if r['success']==side)
            summary.append(x)
        print(v,q,p,'extra',summary[-3]['extra'],[(x['alarm_hit'],x['alarm_alert']) for x in summary[-3:]])
    save(HERE/('resolution_'+name+'.csv'),summary)
if __name__=='__main__':
    import sys
    sources=[('M39',['confirm'])]+[(v,['dev','screen','larger']) for v in sys.argv[2:]]
    compare(sys.argv[1],sources,['M119','M142','M143','M144','M145'])
