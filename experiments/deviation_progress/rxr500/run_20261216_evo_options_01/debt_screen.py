"""Test whether explicit action counts and a distance estimate improve STOP review."""
from cohorts import OUT, HERE, read
from data_options import examples_for
from integrity import affected
from choices import candidates, alarm
from meter import describe, save_csv
from stability import totals


def investigate(group):
    profiles=dict(candidates())
    data=examples_for(group)
    base=OUT/'debt'/group
    assert not affected(base)
    assert len(list(base.glob('*.json')))==len(data)
    output=[]
    for expert in sorted({i['expert'] for i,_,_ in data}):
        subset=[(i,h,s,read(base/(i['key']+'.json'))['evidence']) for i,h,s in data
                if i['expert']==expert]
        for name in ['v72','v82','F36-2-1.5','F46-2-1.5','F47-1.5-1.5']:
            for method in ['parent','add','confirm','veto','replace']:
                rows=[]
                for i,h,seq,evidence in subset:
                    flags=[alarm(x,profiles[name]) for x in seq]
                    x=seq[-1]
                    if x['stop'] and not x['stalled']:
                        assert evidence['t']==x['t']
                        place=evidence['location']
                        far=place in ('short_by_more_than_3m','wrong_branch')
                        if method=='add':
                            flags[-1] |= far
                        if method=='confirm':
                            flags[-1] &= far
                        if method=='veto':
                            flags[-1] &= place!='at_goal'
                        if method=='replace':
                            flags[-1] = far
                    rows.append(describe(i,h,flags))
                output.append(dict(expert=expert,parent=name,rule=method,**totals(rows)))
    save_csv(HERE/('debt_'+group+'.csv'),output)


if __name__=='__main__':
    investigate('dev')
