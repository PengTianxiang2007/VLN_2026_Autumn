from flow_ablate import *
from lite import ROOT
import math
def save_csv(file,rows):
 with file.open('w') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def audit(job):
 g,k,c,group=job
 folder=ROOT/c['capture'];s=folder/'trace.jsonl'
 if not s.exists():s=folder.parent/'trace.jsonl'
 poses=[json.loads(line)['pose'] for line in s.read_text().splitlines()]
 pts=[p.get('position',p.get('xyz')) for p in poses]
 actions={i+1 for i,a in enumerate(c['actions'][:group['full']['rows'][-1][0]]) if a==1}
 real={t for t in actions if math.dist(pts[t],pts[t-1])>.01}
 out={}
 for name,v in group.items():
    hits=set(v['moves'])
    assert hits<=actions
    near=sum(math.dist(pts[i],pts[j])<=1 for i,j in v['links'])
    left=sum(math.dist(pts[i],pts[j])<=1 and max(math.dist(pts[i],p) for p in pts[i:j+1])>=1 for i,j in v['links'])
    out[name]=dict(attempts=len(actions),actual=len(real),fp=len(hits-real),fn=len(real-hits),near=near,left=left)
 return out
def main():
 cases=[];summary=[]
 with ProcessPoolExecutor(10) as pool:
  for g in ('F','open','D','E'):
    pred=json.loads((dest/(g+'.json')).read_text())
    labels={r['key']:r for r in csv.DictReader((HERE/f'cases_{g}.csv').open()) if r['version']=='M13-lite'}
    assert labels.keys()==pred.keys()
    jobs=[(g,k,c,pred[k]) for k,c in inputs(g)]
    for (_,k,c,group),au in zip(jobs,pool.map(audit,jobs)):
      a=labels[k]
      for name,v in group.items():
        rows=v['rows'];alarms=[r for r in rows if r[2]]
        first=str(alarms[0][0]) if alarms else ''
        early=int(any(not r[1] for r in alarms));wide=max(r[3] for r in rows)
        if name=='full':assert (first,early,wide)==(a['first'],int(a['early']),int(a['wide'])),(g,k)
        base=group['full']['rows']
        x=int(bool(first));y=int(a['alarm'])
        cases.append(dict(group=g,key=k,episode=a['episode'],scene=a['scene'],expert=a['expert'],mode=name,success=int(a['success']),spl=float(a['spl']),first=first,reason=alarms[0][4] if alarms else '',alarm=x,early=early,wide=wide,added=int(x>y),removed=int(x<y),changed=int(first!=a['first']),window_changes=sum(u[2]!=b[2] for u,b in zip(rows,base)),links=len(v['links']),places=v['places'],travel=v['travel'],ms=v['ms'],**au[name]))
    print(g,'aligned',flush=True)
 for g in ('F','open','D','E','all'):
  for e in ('both','asena','streamvln'):
   for mode in modes:
    data=[x for x in cases if g in ('all',x['group']) and e in ('both',x['expert']) and x['mode']==mode]
    n=len(data);s=sum(x['success'] for x in data)
    d=dict(group=g,expert=e,mode=mode,n=n,success=s,fail=n-s,spl=round(sum(x['spl'] for x in data)/n,6))
    for j,label in enumerate(['hit','alert']):
        for f in ['alarm','early','wide','added','removed']:
            d[f+'_'+label]=sum(x[f] for x in data if x['success']==j)
    for f in ['changed','window_changes','links','near','left','places','attempts','actual','travel','fp','fn']:
        d[f]=sum(x[f] for x in data)
    d['motion_ms']=round(sum(x['ms'] for x in data)/n,3)
    summary.append(d)
 save_csv(Path('summary.csv'),summary);save_csv(dest/'pairs.csv',cases)
if __name__=='__main__':main()
