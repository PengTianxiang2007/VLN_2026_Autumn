from cache import *
from policy_runtime import shadow,BASE as POL
from supported import PANEL,apply,CONTROLS
from dataclasses import replace
from decisions import apply as old
from panel import PANEL as prev
from collections import defaultdict
import math
decide=shadow.__globals__['decide']
rule=PANEL['M13']
def test(r,e,history):
    h=r['info']
    def run(opt=rule,**kw):
        return apply(dict(r,**kw),e,opt)['alarm']
    def mask(**extra):
        return run(info=dict(h,**extra))
    full=run()
    out=dict(full=full,base_only=r['alarm'],no_memory=run(CONTROLS['M13_no_map']),
        no_stop=full and not r['stop'],stop_only=full and r['stop'],
        no_move_extra=full if r['stop'] else run(CONTROLS['M13_no_map']),
        no_goal_history=mask(same_goal_label=False,goal_candidate=None,left=False),
        no_place=mask(distinct_places=0,confirmed_revisit=False),
        no_dispute=run(state='pending',persistence='',info=dict(h,conflict_windows=0)),
        no_travel=run(advanced=0,info=dict(h,conflict_travel=0,advanced_since_goal=0)),
        no_continuity=run(consecutive=False,persistence=''),
        no_stall=full,no_stage=full,no_approach=full,no_stream_filter=full,
        skip_place=mask(distinct_places=2),skip_travel=run(advanced=2,info=dict(h,conflict_travel=10)),
        skip_duration=mask(conflict_windows=3),skip_confirmation=full,
        base_stop=bool(r['alarm']) if r['stop'] else full)
    if e=='asena' and r['stop']:
        out['no_approach']=old(r,e,replace(prev['M11'],frontier=False))['alarm']
        base=decide(r['x'],{'b':dict(POL[e],end='doorway')})['b']
        out['no_stage']=run(stage=None,alarm=base['alarm'])
    if e=='streamvln' and not r['stop']:
        out['no_stream_filter']=bool(full or r['alarm'])
        out['skip_confirmation']=full or run(track=1,past_t=r['t'])
    def rescore(x,channel=None,**fields):
        if channel:
            hist=history.setdefault(channel,[-10,-10])
            if channel=='ref':assert tuple(hist)==tuple(x['prior_checks'])
            x=dict(x,prior_checks=tuple(hist))
            if not x['stop']:
                hist.pop(0)
                hist.append(x['route_check']+(1 if x['flags']['dual'] else -1) if x['base'] and not x['stalled'] else -10)
        z=decide(x,{'b':POL[e]})['b']
        return run(**dict(shadow(x,e),alarm=z['alarm'],**fields))
    x=r['x']
    assert rescore(x,'ref')==full
    out['no_stall']=rescore(dict(x,stalled=False),'stall',stalled=False)
    out['no_route']=rescore(dict(x,trail=[],route_check=-9,prior_checks=[-9,-9]),route=-9)
    score=x["route_check"]
    if len(x['trail'])>=2:
        z=x['trail'][-1]
        score=(z['track']+(z['cross'] if z['cross'] is not None else -6)+4)/2
    out['last_route']=rescore(dict(x,trail=x['trail'][-1:],route_check=score),'last',route=score)
    out['no_segment_read']=rescore(dict(x,n_seg=0,flags=dict(x['flags'],segment=False)),'seg_read',
                seg=0,state='pending',persistence='',info=dict(h,conflict_windows=0))
    strong=x['base']==2
    if not r['stop']:
        assert x['flags']['dual']==(strong and (x['n_seg']>=2 or x['raw_strength']>=2))
    out['no_segment']=rescore(dict(x,n_seg=0,flags=dict(x['flags'],segment=False,
        dual=strong and x.get('raw_strength',0)>=2)),'seg',seg=0,state='pending',persistence='',info=dict(h,conflict_windows=0))
    out['no_raw_vote']=rescore(dict(x,flags=dict(x['flags'],dual=strong and x['n_seg']>=2)),'raw')
    out['no_dual']=rescore(dict(x,flags=dict(x['flags'],dual=False)),'dual')
    return out

def write(name,items,folder):
    with (folder/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(items[0]))
        w.writeheader();w.writerows(items)
def paired(a,b):
    n=a+b
    return round(min(1.,2*sum(math.comb(n,j) for j in range(min(a,b)+1))/2**n),6)
def report(rows,g,e,v):
    d=dict(group=g,expert=e,version=v,n=len(rows),sr=sum(int(x['success']) for x in rows),spl=round(np.mean([float(x['spl']) for x in rows]),6))
    for label,y in [('hit','0'),('alert','1')]:
        sub=[x for x in rows if x['success']==y]
        for prefix in ('','early_'):
            k=prefix+label
            a=[(x[prefix+v],x[prefix+'full']) for x in sub]
            n=sum(bool(x) for x,_ in a)
            gain=sum(bool(b) and not x for x,b in a)
            loss=sum(bool(x) and not b for x,b in a)
            d.update({k:n,k+'_pct':round(100*n/len(sub),2),k+'_full_add':gain,k+'_full_remove':loss,k+'_p':paired(gain,loss)})
    return d
def main():
    result=[];cases=[]
    for g in ['F','open','D','E']:
        predictions={}
        for f in sorted(dest.glob(g+'_*.base.pkl')):
            key=f.name.split('_',1)[1].split('.')[0]
            e=sources.expert(key)
            pred={};history={}
            for r in pickle.loads(f.read_bytes()):
                variants=test(r,e,history)
                for v,yes in variants.items():
                    if yes:
                        pred.setdefault(v,r['t']+1)
                        if not r['stop']:pred.setdefault('early_'+v,r['t']+1)
            predictions[key]=pred
        vs=list(variants)+['no_link']
        saved=list(csv.DictReader((HERE/('cases_'+g+'.csv')).open()))
        links={x['key']:x for x in saved if x['version']=='M13_no_link'}
        assert len(predictions)==len(links)==(200 if g=='open' else 300)
        for a in saved:
            if a['version']!='M13-lite':continue
            key=a['key'];p=predictions[key];link=links[key]
            if link['first']:
                p['no_link']=int(link['first'])+1
                if int(link['early']):p['early_no_link']=p['no_link']
            for k in ['full','early_full']:
                assert p.get(k,0)==(int(a['first'])+1 if int(a['early' if k.startswith('early') else 'alarm']) else 0),(key,k,a['first'])
            cases.append(dict({k:a[k] for k in ('group','key','expert','scene','episode','success','spl')},
                **{prefix+v:p.get(prefix+v,0) for prefix in ('','early_') for v in vs}))
        for e in ['both','asena','streamvln']:
            sub=[x for x in cases if x['group']==g and e in ('both',x['expert'])]
            for v in vs:result.append(report(sub,g,e,v))
    write('summary.csv',result,Path.cwd())
    for x in cases:
        for prefix in ('','early_'):
            for v in vs:
                k=prefix+v;x[k]=x[k]-1 if x[k] else ''
    write('frames.csv',cases,dest)
if __name__=='__main__':main()
