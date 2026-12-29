"""Evaluate whether the last-turn views alone permit a single spatial STOP question."""
from report import score,save,HERE,OUT,panel,simple
from core.evo_recovery import route_review
from interval_replay import stage_log
from pilot_results import previous,load
import sys

def compare(models,repeat=False):
    stats=[]
    for model in models:
        rows=[]
        for phase in ('dev','screen','larger'):
            for (g,k,c),x in zip(panel(phase),score(phase,model),strict=True):
                assert k==x['key'] and g=='open'
                extra=0
                if x['stop']:
                    t=load(OUT/(model+'_'+phase)/('open_'+k)/'result.json')['memory']['temporal']
                    end=t[-1]['end']
                    a=c['actions'][:end]
                    z=load(OUT/('pilot-spatial_goal_'+phase)/(k+'.json'))
                    assert z['frames']==route_review.stop_views(a,t[-1]['start'],end)
                    assert z['data']==dict(instruction=c['instruction'],commands=''.join('SFLR'[i] for i in a),current=end)
                    whole=previous('M39','confirm',k)[-1]
                    assert whole['ids']==z['frames']
                    st=stage_log(k)
                    assert st['frames']==simple.route_views(a,end)
                    pending=t[-2]['verdict']=='off'
                    judge=z['answer']['result'] in ('unfinished','bypassed','relation')
                    stage=st['answer']
                    extra=int(not pending and stage=='A')
                    one=whole['answer']=='No' if pending else judge
                    if extra and repeat:
                        revised=load(OUT/('confirm-verify_relation_'+phase)/(k+'.json'))
                        assert z['frames']==revised['frames'] and z['data']==revised['data']
                        judge=revised['answer']['result'] in ('unfinished','bypassed','relation')
                    two=whole['answer']=='No' if pending else (stage in 'CD' or stage=='A' and judge)
                else:one=two=False
                rows.append(dict(x,M186=int(one or x['early']),M187=int(two or x['early']),extra=extra))
        for name in ('M186','M187'):
            if repeat and name=='M186':continue
            for exp in ('all','asena','streamvln'):
                a=[r for r in rows if exp in ('all',r['expert'])]
                stats.append(dict(model=model,stop=name,expert=exp,n=len(a),success=sum(r['success'] for r in a),
                    hit=sum(r[name] for r in a if not r['success']),alert=sum(r[name] for r in a if r['success']),
                    extra=sum(r['extra'] for r in a) if name=='M187' else 0))
                if exp=='all':print(stats[-1])
    save(HERE/(('spatial_repeat_' if repeat else 'spatial_stop_')+models[0]+'.csv'),stats)

if __name__=='__main__':
    if sys.argv[1]=='repeat':compare(sys.argv[2:],True)
    else:compare(sys.argv[1:])
