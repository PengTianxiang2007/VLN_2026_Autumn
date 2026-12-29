"""Online features. Sample every item from the completed prefix (no labels, no pose)."""
from collections import deque
from statistics import mean
from inputs import alarms

def facts(history,actions,extra):
    peaks=deque(maxlen=4)
    segments=0
    origin=0
    risk_streak=0
    strong_streak=0
    seen=0
    accepted=0
    seg_total=0
    last_segment=0
    trail=iter(extra.get('trail',[]))
    check=next(trail,None)
    recent_tests=deque(maxlen=3)
    for w,b in zip(history,alarms(history,58)):
        t=w['end']
        if check and check['t']==t:
            recent_tests.append(check)
            check=next(trail,None)
        if 'segment' in w:
            last_segment=t
            seg_total+=1
            if w['segment']['verdict']=='OFF_ROUTE':
                if not segments:origin=w['segment']['start']
                segments+=1
            else:
                segments=0
                if w['segment']['valid']:accepted+=1
        if w['stop']:
            yield dict(t=t,stop=True,base=b,n_seg=segments,n_valid=accepted,n_total=seg_total,
                prev=sum(row['base']==2 for row in peaks),any_prior=seen,raw=w['initial'],
                off=w['read']['stop']=='elsewhere',position=w['endpoint']['position'],
                final=w.get('final_review',{}).get('judgment'),gap=w.get('neighborhood',{}).get('assessment'),
                arrival=extra.get('end',{}),trail=list(recent_tests))
            continue
        risk_streak=risk_streak+1 if b else 0
        strong_streak=strong_streak+1 if b==2 else 0
        step=dict(t=t,stop=False,base=b,n_seg=segments,n_valid=accepted,n_total=seg_total,
            recent_segment=t-last_segment<=12,age=t-origin if segments else 0,raw=w['initial'],
            raw_strength=sum(v['raw'] for v in list(peaks)[-2:])+w['initial'],
            continuous=strong_streak,risk_run=risk_streak,any_prior=seen,
            prev=sum(row['base']==2 for row in peaks),trail=list(recent_tests),
            missed=w.get('trace_event',{}).get('state') in ('different','past','returning'),
            movement=actions[w['start']:t].count(1))
        if b==2:seen+=1
        peaks.append(step)
        yield step

def components(x):
    if x['stop']:
        current=x['base']==2
        raw=x['off'] and x['position'] in ('outside','wrong_place')
        continued=(x['prev']>0 or x['n_seg']>=2)
        wrong=x['final']=='wrong' or x['gap'] in ('substantial','incompatible')
        return dict(full=current,double=current and (raw or continued or wrong),linked=current and continued,
                    certain=current and ((raw and continued) or wrong),
                    divergent=current and (raw or wrong),proven=current and raw and continued)
    strong=x['base']==2
    persistent=x['continuous']>=2
    raw=x['raw_strength']>=2
    seg=x['n_seg']>=2
    jointly=strong and seg and raw
    past=strong and x['missed']
    multiple=persistent and (raw or seg)
    long_dispute=x['n_seg']>=5 and x['recent_segment']
    return dict(full=strong,sustained=multiple,linked=jointly or long_dispute,
                joint=jointly,grounded=jointly or past or long_dispute,
                dual=strong and (seg or raw),segment=strong and seg,late=persistent and x['prev']>=2,
                prior=strong and x['prev']>0 and (raw or seg),turn=strong and raw)
