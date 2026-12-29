"""Development factor comparisons. All endpoints below are independent of route claims."""
from pilot_results import decisions
from report import save,HERE,OUT,panel,score,entries,aggregate
from statistics import mean
import sys

def persistent(seq,rule):
    for j,t in enumerate(seq):
        if t['stop']:break
        if not t['alarm']:continue
        assert j>=1 and seq[j-1]['verdict']=='off' and t['verdict']=='off'
        if rule=='M123' and len(t['proof'])>len(seq[j-1]['proof']):continue
        if rule=='M124' and (j<2 or seq[j-2]['verdict']!='off'):continue
        return t['end']
    return None

def combine(phases,base,versions,ends,name):
    assert set(phases)<={'dev','screen','larger'} and base in ('dev','confirm')
    assert not set(ends)&{'M113','M114','M115','M160','M161','M162','M163'}
    roots=decisions(phases,ends,base)
    cohort=[r for p in phases for r in panel(p)]
    records=[]
    for v in versions:
        src='M39' if v in ('M123','M124') else v
        parts=['confirm'] if base=='confirm' and src=='M39' else phases
        rows={(r['group'],r['key']):(part,r) for part in parts for r in score(part,src)}
        for i,(g,k,c) in enumerate(cohort):
            part,x=rows[g,k]
            assert g=='open'
            if src!=v: early=persistent(entries(part,src,g,k,c)[0],v)
            else:early=x['first'] if x['early'] else None
            for endpoint in ends:
                r=roots[endpoint][i]
                assert r['key']==k and (x['success'],x['spl'])==(r['success'],r['spl'])
                alarm=int(early is not None or r['terminal'])
                first=early if early is not None else len(c['actions'])-1 if alarm else ''
                records.append(dict(expert=r['expert'],key=k,scene=x['scene'],rule=v,endpoint=endpoint,
                    success=x['success'],spl=x['spl'],early=int(early is not None),terminal=r['terminal'],
                    alarm=alarm,first=first,calls=r['calls']))
    save(OUT/(name+'_frontier_rows.csv'),records)
    summary=[]
    for v in versions:
        for end in ends:
            for exp in ('all','asena','streamvln'):
                a=[r for r in records if r['rule']==v and r['endpoint']==end and exp in ('all',r['expert'])]
                info=dict(transit=v,end=end,expert=exp,n=len(a),sr=sum(r['success'] for r in a),
                          spl=round(mean(r['spl'] for r in a),6),calls=sum(x['calls'] for x in a))
                for z,kind in enumerate(('hit','alert')):
                    for method in ('alarm','early','terminal'):
                        info[method+'_'+kind]=sum(x[method] for x in a if x['success']==z)
                summary.append(info)
        q=summary[-3*len(ends):]
        print(v,'early',q[0]['early_hit'],q[0]['early_alert'],'totals / ASENA / Stream',
            [(z['end'],z['alarm_hit'],z['alarm_alert'],q[i+1]['alarm_alert'],q[i+2]['alarm_alert']) for i,z in enumerate(q) if i%3==0])
    save(HERE/(name+'_frontier.csv'),summary)

if __name__=='__main__':
    for base in ('dev','confirm'):
        combine(['dev','screen','larger'],base,['M39','M123','M124'],['M39','M81','M82','M83','M90','M95'],'consistency_'+base)
