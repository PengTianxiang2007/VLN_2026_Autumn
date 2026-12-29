from replay_lite import *
from core.evo_recovery import spatial
import os,cv2,time
cv2.setNumThreads(1)
dest=Path(os.environ['ABL_OUT'])
def command(a,b,act):return 'advanced' if act==1 else 'rotation'
def diff(a,b,act):return 'static' if cv2.norm(a,b,cv2.NORM_L1)/a.size<=1 else command(a,b,act)
def unknown(a,b,act):return 'unknown'
modes=dict(full=spatial.motion,diff=diff,command=command,unknown=unknown)
def run(job):
    group,key,c=job
    expert=sources.expert(key)
    fresh=group=='F'
    raw=read(cohort.OUT/'json_pass'/(key+'.json')) if fresh else sources.source(group,key)
    features=cohort.OUT/'features' if fresh else sources.DEST/'features'/group
    with np.load(features/(key+'.npz')) as f:gray=f['gray']
    reps={r['t']:r for r in raw['extra']['repeat']}
    result={}
    for name,func in modes.items():
        cost=0
        def motion(*args):
            nonlocal cost
            t=time.process_time_ns()
            ret=func(*args)
            cost+=time.process_time_ns()-t
            return ret
        spatial.motion=motion
        replies=FreshReplies(key) if fresh else Responses(group,key)
        agent=Prefix(c['instruction'],expert,200 if fresh and expert=='asena' else 500,replies.ask,replies.stage)
        def image(i,selected):
            assert i<=replies.active
            return gray[i],local_view(gray[i]) if selected else None
        rows=[]
        for w in raw['windows']:
            t=replies.active=w['end']
            r=agent.advance(w,c['actions'][w['start']:t],image,reps.get(t))
            d=apply(r,expert,PANEL['M13'])
            agent.bank.record_decision(r,d,r['info']['frames'])
            rows.append([t,int(w['stop']),int(d['alarm']),int(d['wide']),d['reason']])
        if fresh:replies.check()
        b=agent.bank
        result[name]=dict(rows=rows,travel=b.advanced,places=len(b.places),ms=cost/1e6,
            links=[[e['frame'],e['t']] for e in b.events if e['kind']=='revisit'],
            moves=[r['frame'] for r in b.frames if r['motion']=='advanced'])
    return key,result
if __name__=='__main__':
    with ProcessPoolExecutor(12) as pool:
        for g in ['F','open','D','E']:
            data=dict(pool.map(run,((g,k,c) for k,c in inputs(g))))
            (dest/(g+'.json')).write_text(json.dumps(data))
            print(g,len(data),flush=True)
