"""OpenNav paired diagnostic. Freeze one transit signal while replacing only STOP."""
from statistics import mean
from pilot_results import previous, load
from report import score, panel, save, HERE, OUT
from cohort_night import simple
from core.evo_recovery import route_review_stop


def terminal(service, phase, k, c):
    a = c['actions'][:-1]
    assert c['actions'][-1] == 0
    stage = load(OUT / (service+'-stage_'+phase) / (k+'.json'))
    radius = (previous('M119','confirm',k)[-1] if service == 'confirm' else
              load(OUT / ('pilot-radius_'+phase) / (k+'.json')))
    assert stage['data'] == 'Navigation instruction: '+c['instruction']
    assert stage['frames'] == simple.route_views(a, len(a))
    assert (radius['frames'],radius['data']) == route_review_stop.approach(c['instruction'], a)
    return stage['answer'],radius['answer']['assessment']


def apply(stage, gap, policy):
    if stage is None:
        return False,0
    if policy == 'M119':
        return gap in ('substantial','incompatible'),0
    if stage != 'A':
        return stage in ('C','D'),0
    if policy == 'M51':
        return True,0
    if policy == 'M80':
        return False,0
    assert policy == 'M120'
    return gap in ('substantial','incompatible'),1


def compare(save_as, transits):
    phases=['dev','screen','larger']
    inputs=[(p,k,c) for p in phases for g,k,c in panel(p) if g=='open']
    reference=score('confirm','M119')
    assert len(reference) == len(inputs) == 200
    probes={}
    for service in ('pilot','confirm'):
        for (phase,k,c),row in zip(inputs,reference):
            assert row['key']==k
            probes[service,k]=terminal(service,phase,k,c) if row['stop'] else (None,None)
    all_rows=[]
    table=[]
    for v in transits:
        pieces=['confirm'] if (OUT/(v+'_confirm')).exists() else phases
        data=[x for p in pieces for x in score(p,v)]
        assert len(data)==200
        for service in ('pilot','confirm'):
            for policy in ('M51','M80','M119','M120'):
                runs=[]
                for base,r in zip(reference,data):
                    assert all(r[j]==base[j] for j in ('key','success','spl','actions','calls','stop'))
                    stage,gap=probes[service,r['key']]
                    reject,extra=apply(stage,gap,policy)
                    if policy=='M119' and service=='confirm':
                        assert bool(base['terminal'])==reject
                    runs.append(dict(transit=v,service=service,policy=policy,expert=r['expert'],
                        key=r['key'],success=r['success'],spl=r['spl'],early=r['early'],
                        stage=stage if policy!='M119' else '',assessment=gap if extra or policy=='M119' else '',
                        terminal=int(reject),alarm=int(bool(r['early'] or reject)),extra=extra,calls=r['calls']+extra))
                all_rows.extend(runs)
                for exp in ('all','asena','streamvln'):
                    part=[x for x in runs if exp in ('all',x['expert'])]
                    q=dict(transit=v,service=service,policy=policy,expert=exp,n=len(part),
                        success=sum(r['success'] for r in part),spl=round(mean(r['spl'] for r in part),6),
                        calls=sum(r['calls'] for r in part),extra=sum(r['extra'] for r in part))
                    for s,kind in enumerate(('hit','alert')):
                        for field in ('early','terminal','alarm'):
                            q[field+'_'+kind]=sum(r[field] for r in part if r['success']==s)
                    table.append(q)
                print(v,service,policy,'extra',table[-3]['extra'],
                    [(x['alarm_hit'],x['alarm_alert']) for x in table[-3:]])
    save(HERE/('stage_'+save_as+'.csv'),table)
    save(OUT/('stage_'+save_as+'_rows.csv'),all_rows)


if __name__=='__main__':
    import sys
    compare(sys.argv[1],sys.argv[2:] or ['M39'])
