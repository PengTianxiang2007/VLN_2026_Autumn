import os,cv2,pickle
from replay_lite import *
cv2.setNumThreads(1)
dest=Path(os.environ['ABL_OUT'])
def run(job):
    group,key,c=job
    out=dest/(group+'_'+key+'.base.pkl')
    if out.exists():return
    expert=sources.expert(key)
    fresh=group=='F'
    raw=read(cohort.OUT/'json_pass'/(key+'.json')) if fresh else sources.source(group,key)
    features=cohort.OUT/'features' if fresh else sources.DEST/'features'/group
    with np.load(features/(key+'.npz')) as f: gray=f['gray']
    replies=FreshReplies(key) if fresh else Responses(group,key)
    agent=Prefix(c['instruction'],expert,200 if fresh and expert=='asena' else 500,replies.ask,replies.stage)
    reps={r['t']:r for r in raw['extra']['repeat']}
    def image(i,selected):
        assert i<=replies.active
        return gray[i],local_view(gray[i]) if selected else None
    for w in raw['windows']:
        t=replies.active=w['end']
        row=agent.advance(w,c['actions'][w['start']:t],image,reps.get(t))
        row['x']=agent.adapter.base.latest
    if fresh: replies.check()
    out.write_bytes(pickle.dumps(agent.rows))
if __name__=='__main__':
    with ProcessPoolExecutor(12) as pool:
        for g in ['F','open','D','E']:
            for i,_ in enumerate(pool.map(run,((g,k,c) for k,c in inputs(g)))):
                if i%50==49:print(g,i+1,flush=True)
