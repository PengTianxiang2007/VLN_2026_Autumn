"""OpenNav signal complementarity. Only questions with matching checkpoint times."""
from pilot_results import decisions
from report import entries,panel,HERE,OUT,save
from statistics import mean
from core.evo_recovery import simple

def simulate(v,r,b):
    previous=False
    for a,t in zip(r,b):
        assert (a['end'],a['stop'])==(t['end'],t['stop'])
        if a['stop']:break
        off=a['verdict']=='off'
        triggers={'M39':False,'M96':off and previous,'M97':previous,'M116':off,'M117':off,'M118':off and not previous}
        extra=triggers[v]
        alarm=(a['alarm'] if v=='M39' else extra and t['margin']>(0 if v=='M117' else simple.ROUTE_MARGIN))
        yield a['end'],alarm,int(extra)
        previous=off

def evaluate():
    ends=['M39','M82','M83','M90']
    rows={v:{r['key']:r for r in seq} for v,seq in decisions(['dev','screen','larger'],ends,'confirm').items()}
    cohort=[]
    for g,k,c in panel('confirm'):
        r,m,*_=entries('confirm','M39',g,k,c)
        b=entries('confirm','M13-simple',g,k,c)[0]
        assert len(r)==len(b) and all(t['views']==simple.route_views(c['actions'],t['end']) for t in b)
        cohort.append((k,r,b))
    records=[]
    for v in ('M39','M96','M97','M116','M117','M118'):
        for name in ends:
            for k,r,b in cohort:
                x=rows[name][k]
                seq=list(simulate(v,r,b))
                early=next((i for i,(t,a,e) in enumerate(seq) if a),None)
                total=x['calls']+sum(item[-1] for item in seq)
                through=total if early is None else early+1+sum(item[-1] for item in seq[:early+1])
                records.append(dict(rule=v,endpoint=name,expert=x['expert'],key=k,success=x['success'],spl=x['spl'],
                    early=int(early is not None),alarm=int(early is not None or x['terminal']),
                    first=seq[early][0] if early is not None else r[-1]['end'] if x['terminal'] else '',
                    calls=total,through=through,extra=total-x['calls']))
    save(OUT/'cross_read_cases.csv',records)
    summary=[]
    for v in ('M39','M96','M97','M116','M117','M118'):
        for name in ends:
            for expert in ('all','asena','streamvln'):
                group=[r for r in records if r['rule']==v and r['endpoint']==name and expert in ('all',r['expert'])]
                info=dict(rule=v,endpoint=name,expert=expert,n=len(group),success=sum(x['success'] for x in group),spl=round(mean(x['spl'] for x in group),6))
                for s,label in enumerate(('hit','alert')):
                    for kind in ('alarm','early'):info[kind+'_'+label]=sum(r[kind] for r in group if r['success']==s)
                for kind in ('calls','through','extra'):info[kind]=sum(r[kind] for r in group)
                summary.append(info)
        print(v,'early',info['early_hit'],info['early_alert'],'SL. Total (end,hit,alert,extra over endpoint,through)',[(a['endpoint'],a['alarm_hit'],a['alarm_alert'],a['extra'],a['through']) for a in summary[-12::3]])
    save(HERE/'cross_read.csv',summary)
if __name__=='__main__':evaluate()
