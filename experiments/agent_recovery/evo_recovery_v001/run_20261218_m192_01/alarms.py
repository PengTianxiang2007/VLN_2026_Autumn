"""List the pre-intervention alerts for a smaller development trial without using success labels."""
from pairs import HERE, OUT, EXPERTS, read, write

for group in ('pilot','expand'):
    rows=[]
    for name in EXPERTS:
        alerts=[]
        for eid in (HERE/(group+'.txt')).read_text().split():
            r=read(OUT/'frozen'/(name+'-'+eid)/'validated.json')
            if r['alarm'] is not None:
                alerts.append(eid)
            rows.append(dict(expert=name, episode=eid, **r))
        print(group,name,len(alerts),alerts)
        (HERE/f'{group}-{name}.txt').write_text('\n'.join(alerts)+'\n')
    print('verified',sum(r['verified_requests'] for r in rows))
    if not (HERE/f'{group}_verified.csv').exists():
        write(HERE/f'{group}_verified.csv', rows)
