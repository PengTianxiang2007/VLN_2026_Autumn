"""Offline checks on confirmed choices, never used for inference or filtering."""
from stats import HERE,OUT,ROOT,load,write,split,source
import sys,json,math,re,statistics
from functools import lru_cache

def xyz(p):
    return p.get('position') or p['xyz']
@lru_cache(None)
def poses(k):
    p=ROOT/source[k]['capture']
    if p.name=='policy_front':p=p.parent
    return [json.loads(x)['pose'] for x in (p/'trace.jsonl').read_text().splitlines()]
def check(f):
    traj=poses(f['tag'])
    a,b=f['at'],f['via']
    p=traj[a]
    yaw=-math.pi/2-(math.radians(p['yaw_deg']) if 'xyz' in p else p['heading_rad'])
    x,y,z=xyz(p)
    path=[xyz(t) for t in traj[a:b+1]]
    dist=sum(math.dist(u,v) for u,v in zip(path,path[1:]))
    x1,_,z1=path[-1]
    lateral=math.cos(yaw)*(z1-z)-math.sin(yaw)*(x1-x)
    forward=math.cos(yaw)*(x1-x)+math.sin(yaw)*(z1-z)
    name=f['exits'][f['choice']-1].strip().lower()
    match=re.match(r'^(left|right)\b|^(左|右)',name)
    side=0 if not match else 1 if match[0] in ('right','右') else -1
    return dict(length=dist,net=math.dist(path[0],path[-1]),lateral=lateral,forward=forward,
                side=side,conflict=side*lateral<-.35)
def summary(phase,v,panel):
    d=load(OUT/phase/(v+'.json'))
    rec=[f for k,r in d.items() if k in split[panel] for f in r['records']]
    chosen=[check(f) for f in rec if f.get('choice')]
    n=len(chosen)
    return dict(phase=phase,variant=v,records=len(rec),picked=n,
       motion_median=round(statistics.median(r['length'] for r in chosen),2) if n else '',
       no_motion=sum(r['length']<.01 for r in chosen),
       at_most_one_step=sum(r['length']<=.251 for r in chosen),
       at_least_three_steps=sum(r['length']>=.74 for r in chosen),
       side=sum(r['side']!=0 for r in chosen),side_conflict=sum(r['conflict'] for r in chosen),
       direction_only=sum(any(re.fullmatch(r'(?:left|right|straight|forward|ahead|back|左|右|前|直行)[. ]*',e.strip().lower()) for e in f['exits']) for f in rec),
       closed=sum(any(re.search(r'\b(closed|shut|blocked|locked)\b',e.lower()) for e in f['exits']) for f in rec))
if __name__=='__main__':
    panel,*phases=sys.argv[1:]
    for phase in phases:
        vs=['T','T0'] if phase=='control' else list(load(HERE/(phase+'.json'))['modes'])
        rows=[summary(phase,v,panel) for v in vs]
        write(HERE/phase/('motion_'+panel+'.csv'),rows)
        for row in rows:print(*row.values())
