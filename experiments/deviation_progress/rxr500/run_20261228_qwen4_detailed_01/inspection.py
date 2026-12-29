"""Review actual stored records in mixed order and then reveal their sources."""
from stats import HERE,OUT,write,load,Counter
import sys
def score(name,report):
    actual=load(OUT/'audit'/(name+'.json'))
    ratings=(HERE/report/(name+'.txt')).read_text().splitlines()
    ratings=[line.split(maxsplit=2) for line in ratings if line.strip() and not line.startswith('#')]
    assert len(ratings)==len(actual)
    rows=[];totals={}
    for i,((n,rating,reason),f) in enumerate(zip(ratings,actual),1):
        origin=f['origin']
        assert int(n)==i and len(rating)==4 and all(c in 'yun-' for c in rating), (n,i,rating)
        at,exits,choice,via=rating
        assert (at!='-' and exits!='-' and (choice!='-')==bool(f['choice']) and (via!='-')==bool(f['choice'])),(i,rating,f['choice'])
        if at=='n':assert exits!='y',(i,rating)
        assert not (via=='y' and choice!='y'),(i,rating)
        rows.append(dict(index=i,source=origin,tag=f['tag'],at=f['at'],exits=' | '.join(f['exits']),choice=f['choice'],via=f['via'],
                         fork_visible=at,exits_match=exits,choice_match=choice,via_confirms=via,note=reason))
        c=totals.setdefault(origin,Counter())
        c['n']+=1
        for field,code in zip(('location','exits','choice','via'),rating):c[field+'_'+code]+=1
        c['grounded']+=int(at=='y' and exits=='y')
        c['confirmed']+=int(at=='y' and exits=='y' and via=='y')
        c['unresolved']+=int(at=='y' and exits=='y' and choice=='-')
        c['selected']+=int(choice!='-')
        c['no_clear_error']+=int(at=='y' and exits=='y' and choice!='n')
    records=[]
    for origin,c in sorted(totals.items()):
        cols=['n','grounded','no_clear_error','selected','confirmed','unresolved']+[k+'_'+m for k in ('location','exits','choice','via') for m in ('y','u','n')]
        records.append(dict(source=origin,**{k:c[k] for k in cols}))
    write(HERE/report/(name+'_rows.csv'),rows)
    write(HERE/report/(name+'_summary.csv'),records)
    print((HERE/report/(name+'_summary.csv')).read_text())
if __name__=='__main__':score(*sys.argv[1:])
