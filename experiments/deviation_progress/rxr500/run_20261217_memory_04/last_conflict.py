"""Can a single last, unconfirmed disagreement survive a change of question at STOP?"""
from statistics import mean
from report import score,OUT,HERE,panel,save,simple
from pilot_results import previous,load
from stage_confirmation import terminal,apply
import sys


def answer(v,pending,no,whole,stage,gap,global_no,lp):
    if v in ('M51','M80'):
        return apply(stage,gap,v)
    if v=='M180':
        if pending:return global_no,0
        return apply(stage,gap,'M120')
    if v in ('M178','M179'):
        if pending:return no,0
        if v=='M178' and stage in ('C','D'):return True,0
        return lp[stage]-lp['B']>simple.STOP_MARGIN,0
    if v in ('M170','M171','M172'):
        same=global_no if v=='M171' else no
        if pending:return same,0
        if stage=='A' and v!='M172':return same,1
        return stage in ('C','D'),0
    if v in ('M166','M167','M168') and pending:return no,0
    if v=='M169' and pending and stage=='B':return no,1
    if v in ('M39','M166'):return whole,0
    if v in ('M119','M167'):return apply(stage,gap,'M119')
    assert v in ('M120','M168','M169')
    return apply(stage,gap,'M120')


def compare(service,versions,phases=('dev','screen','larger'),save_as=None,distance=False):
    phases=list(phases)
    assert phases==['dev','screen','larger'][:len(phases)]
    tasks=[(p,k,c) for p in phases for g,k,c in panel(p)]
    keys={job[1] for job in tasks}
    policies=['M39','M166','M119','M167','M120','M168','M169','M170','M171','M172','M178','M179','M180','M51','M80']
    if distance:policies=['M168','M170','M175','M176']
    evidence={}
    alternatives={}
    for (phase,k,c),x in zip(tasks,score('confirm','M39')[:len(tasks)],strict=True):
        assert x['key']==k
        if x['stop']:
            stage,gap=terminal(service,phase,k,c)
            last=previous('M39','confirm',k)[-1]
            assert last['ids'][-1]==x['actions']
            global_answer=previous('M13-simple','confirm',k)[-1]
            assert global_answer['end']==last['end']
            lp=load(OUT/(service+'-stage_'+phase)/(k+'.json'))['lp']
            evidence[k]=(last['answer']=='No',bool(x['terminal']),stage,gap,global_answer['answer']=='No',lp)
            if distance and stage=='A':
                from core.evo_recovery import route_review_stop
                frames,_=route_review_stop.approach(c['instruction'],c['actions'][:-1])
                for ident,query,reject in [('M175','verify_near','No'),('M176','verify_far','Yes')]:
                    raw=load(OUT/('confirm-'+query+'_'+phase)/(k+'.json'))
                    assert raw['ids']==frames and raw['context']==last['context']
                    alternatives[ident,k]=raw['answer']==reject
    counts=[]
    out=[]
    for t in versions:
        parts=['confirm'] if (OUT/(t+'_confirm')).exists() else phases
        records=[]
        for p in parts:
            for x in score(p,t):
                k=x['key']
                if k not in keys:continue
                seq=load(OUT/(t+'_'+p)/('open_'+k)/'result.json')['memory']['temporal']
                assert len(seq)==x['calls']
                pending=x['stop'] and seq[-2]['verdict']=='off'
                for v in policies:
                    arm='M168' if v in ('M175','M176') else v
                    alarm,extra=answer(arm,pending,*evidence[k]) if x['stop'] else (False,0)
                    if v!=arm and extra:
                        alarm=alternatives[v,k]
                    records.append(dict(transit=t,stop=v,key=k,expert=x['expert'],success=x['success'],
                        spl=x['spl'],early=x['early'],pending=int(pending),end=int(alarm),
                        alarm=int(bool(x['early'] or alarm)),extra=extra,calls=x['calls']+extra))
        assert len(records)==len(tasks)*len(policies)
        out.extend(records)
        for v in policies:
            for exp in ('all','asena','streamvln'):
                a=[r for r in records if r['stop']==v and exp in ('all',r['expert'])]
                info=dict(transit=t,stop=v,expert=exp,n=len(a),success=sum(r['success'] for r in a),
                    spl=round(mean(r['spl'] for r in a),6),extra=sum(r['extra'] for r in a),calls=sum(r['calls'] for r in a))
                for y,kind in enumerate(('hit','alert')):
                    for z in ('early','pending','end','alarm'):
                        info[z+'_'+kind]=sum(r[z] for r in a if r['success']==y)
                counts.append(info)
        print(t,'policy | hit | alert | A hit | S alert | extra',
              [(x['stop'],x['alarm_hit'],x['alarm_alert'],counts[i+1]['alarm_hit'],
                counts[i+2]['alarm_alert'],x['extra']) for i,x in enumerate(counts)
               if x['transit']==t and x['expert']=='all'])
    name=save_as or service
    save(HERE/('pending_'+name+'.csv'),counts)
    save(OUT/('pending_'+name+'_rows.csv'),out)


if __name__=='__main__':
    compare(sys.argv[1],sys.argv[2:])
