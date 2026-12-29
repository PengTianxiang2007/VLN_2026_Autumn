"""Score realized branches only. Carry native results for an unchanged entire run."""
import csv,sys,statistics,json
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from pairs import OUT,read,EXPERTS,trace,events,signature
W=OUT/'one_edit'
rows=list(csv.DictReader((here.parent/'H9_development.csv').open()))
assert len(rows)==len({(r['expert'],r['episode'],r['seed'])for r in rows})==100
assert len(list(W.glob('*-*.json')))==36
def report(data):
    for k in ('base','h9','H11','H12'):
        ys=[r[k] for r in data]
        print(k,sum(ys),len(data),round(statistics.mean(x[k+'_spl']for x in data),6),
              'rescued/harmed',sum(x[k]>x['base']for x in data),sum(x[k]<x['base']for x in data))
out=[]
for row in rows:
    a,key=row['expert'],row['episode']
    f=W/(a+'-'+key+'.json')
    info=read(f) if f.exists() else {}
    opts=info.get('choices',{})
    dst=W/a/('episode-'+key)
    results={}
    for label in dst.glob('*/labels.json'):
        res=read(label.parent/'result.json')
        assert res['seed']==100 and res['episode_id']==key and res['expert']==a and res['takeovers']==1 and res['external_moves']==0
        assert res['decisions'][0]['effective_at']==info['frame']
        for v in read(label):
            assert res['decisions'][0]['expert_input']['instruction']==opts[v]
            results[v]=res
    if set(results)!=set(opts):continue
    entry=dict(expert=a,episode=key,seed=100,frame=info.get('frame',''),interventions=int(bool(opts)),external_moves=0,
               base=int(row['before']),base_spl=float(row['base_spl']),h9=int(row['after']),h9_spl=float(row['spl']))
    for v in ('H11','H12'):
        item=results.get(v)
        entry[v]=item['success'] if item else entry['base']
        entry[v+'_spl']=item['spl'] if item else entry['base_spl']
        entry[v+'_steps']=item['steps'] if item else int(row['baseline_steps'])
        entry[v+'_handoff_to_score_s']=round(item['seconds']-item['decisions'][0]['takeover_seconds'],3) if item else ''
    out.append(entry)
for a in EXPERTS:
    part=[x for x in out if x['expert']==a and x['interventions']]
    print(a,'changed',len(part))
    if part:report(part)
if len(out)==100:
    report(out)
    with (here/'paired.csv').open('x') as f:
        w=csv.DictWriter(f,fieldnames=out[0]);w.writeheader();w.writerows(out)
