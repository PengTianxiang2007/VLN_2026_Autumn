"""Offline H14. Decide from the first review before opening any score file."""
from pathlib import Path
import sys,csv,statistics
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from pairs import OUT,read,events
from h14 import eligible as gate_rule
W=OUT/'one_edit'
def gate(info):
    path=OUT/('h9-full-'+info['expert'])/('episode-'+info['episode'])
    seq=iter(events(path))
    review=next(x for x in seq if x.get('job')=='review')
    assert review['data']==info['reply']['data'] and review['frames']==info['reply']['frames']
    for x in seq:
        if x['kind']=='decision':
            return False
        if x.get('job')=='choose':
            a=x['answer']
            return gate_rule(a,x['frames'],x['data']['options'])
    raise ValueError('Missing decision')
eligible=set()
changed=set()
for path in W.glob('*-*.json'):
    info=read(path)
    if gate(info):
        k=info['expert'],info['episode']
        eligible.add(k)
        if 'H11' in info['choices']:changed.add(k)
print('extra queries',len(eligible),'switches',sorted(changed))
if __name__=='__main__' and (HERE/'paired.csv').exists():
    rows=list(csv.DictReader((HERE/'paired.csv').open()))
    for r in rows:
        k=(r['expert'],r['episode'])
        v='H11' if k in changed else 'h9'
        r.update(H14_source=v,H14=int(r[v]),H14_spl=float(r[v+'_spl']),extra_review=int(k in eligible))
    print(sum(r['H14'] for r in rows),statistics.mean(r['H14_spl']for r in rows))
    with (HERE/'H14_replay.csv').open('x') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
