"""A prefix at a time: call the unmodified v106 reader and attach an episode graph."""
from sources import DATA,events
from runtime import Monitor, decide
from choices import requirements
from core.evo_recovery.spatial import RouteMemory
from extract import sample_frames


class SpatialMonitor:
    def __init__(self,text,policy,ask,stage,thumbnail=None,budget=500):
        self.base=Monitor(text,requirements(policy),ask,thumb=thumbnail,classify=stage)
        self.policy=policy
        self.memory=RouteMemory(text,budget)

    def advance(self,w,executed,image,repeat=None):
        s,t=w['start'],w['end']
        assert s==len(self.base.front.actions) and len(executed)==t-s
        selected=set(sample_frames([None]*s+executed,s,t))
        for frame in range(len(self.memory.frames),t+1):
            gray,feat=image(frame,frame in selected)
            self.memory.push(frame,executed[frame-s-1] if frame else None,gray,feat,frame==t)
        x=self.base.advance(w,executed,repeat)
        d=decide(x,{'baseline':self.policy})['baseline']
        m=self.memory.review(w,x['base'])
        return dict(**m,alarm=d['alarm'],wide=d['review'],score=d['score'],stop=w['stop'],
                    b=x['base'],raw=x['raw'],seg=x['n_seg'],stalled=x['stalled'],
                    route=x['route_check'],g=x.get('arrival',{}).get('global'),
                    stage=x.get('stage',{}).get('distance'),near=x.get('nearby'),
                    position=x.get('position'),final=x.get('final'),proposal=w['read']['stop'],
                    gap=x.get('gap'),order=w.get('order_check',{}).get('motion'),
                    proximity=w.get('local_check',{}).get('proximity'))


class Responses:
    """Recover only exactly requested historical responses."""
    def __init__(self,group,key):
        self.active=0
        self.cache={(r['end'],r['job']):r for phase in ('binary','stage')
                    for r in events(DATA[group]/phase/(key+'.jsonl')) if 'error' not in r}

    def ask(self,ids,t,job,prompt,context):
        r=self.cache[t,job]
        assert max(ids)==t<=self.active and r['context']==context and r['ids']==ids
        return round(r['lp'].get('No',r['floor'])-r['lp'].get('Yes',r['floor']),5)

    def stage(self,t,ids):
        r=self.cache[t,'stage']
        assert t==self.active and ids==r['ids']
        return dict(t=t,lp=r['lp'])
