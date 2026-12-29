"""Explain actual endpoint decisions with a disjoint denominator per branch."""
import json,sys
from report import score,OUT,HERE,save
from statistics import mean


def inspect(phase,v):
    rows=[]
    for x in score(phase,v):
        d=OUT/(v+'_'+phase)/(x['group']+'_'+x['key'])
        m=json.loads((d/'result.json').read_text())['memory']
        t=m['temporal'];last=t[-1]
        request=json.loads((d/'requests.jsonl').read_text().splitlines()[-1])
        extra=0
        quote=''
        if not last['stop']:
            state='no_stop'
            assert 'arrival' not in m['progress']
        else:
            r=m['progress']['arrival']
            assert (r['frame'],r['views'],r['verdict'])==(last['end'],last['views'],last['verdict'])
            assert (r['verdict']=='off')==bool(x['terminal'])
            if len(t)==1:
                state='initial'
            elif v in ('M189','M191') and t[-2]['verdict']=='off':
                state='prior_off'
                assert r['whole']==request['parts'][0]['answer']
                assert (r['whole']=='No')==bool(x['terminal'])
            else:
                state=r['stage']
                assert state==request['parts'][0]['answer']
                assert len(request['parts'])==1+int(state=='A')
                if state=='A':
                    extra=1
                    assert request['parts'][1]['frames']==r['approach_views']
                    if 'goal' in r:
                        q=r['goal'].strip(' ."').casefold()
                        quote=int(bool(q and q in m['progress']['instruction'].casefold()))
                else:
                    assert (state in ('C','D'))==bool(x['terminal'])
        assert len(t)+extra==x['calls']
        transit=t[:-1] if last['stop'] else t
        once=any(s['verdict']=='off' for s in transit)
        twice=any(a['verdict']==b['verdict']=='off' for a,b in zip(transit,transit[1:]))
        assert once==bool(x['conflict']) and twice==bool(x['early'])
        assert x['alarm']==int(twice or x['terminal'])
        rows.append(dict(expert=x['expert'],version=v,key=x['key'],success=x['success'],spl=x['spl'],once=int(once),
            state=state,extra=extra,terminal=x['terminal'],early=x['early'],alarm=x['alarm'],
            first_stop=int(bool(x['terminal'] and not x['early'])),quote=quote))
    return rows


def build(prefix,phase,version):
    rows=inspect(phase,version)
    out=[]
    variants=[]
    for expert in ('all','asena','streamvln'):
        panel=[x for x in rows if expert in ('all',x['expert'])]
        # Only change which of the already observed judgments cause a notification.
        for name,alarm in (
            ('as_run',lambda r:r['alarm']),
            ('one_conflict',lambda r:r['once'] or r['terminal']),
            ('without_endpoint',lambda r:r['early']),
            ('endpoint_only',lambda r:r['terminal']),
            ('accept_A',lambda r:r['early'] or (r['state']!='A' and r['terminal'])),
            ('reject_A',lambda r:r['state']=='A' or r['alarm'])):
            row=dict(expert=expert,version=version,rule=name,n=len(panel),
                     spl=round(mean(r['spl'] for r in panel),6))
            for flag,kind in enumerate(('fail','success')):
                sample=[r for r in panel if r['success']==flag]
                row[kind]=len(sample)
                row['alarm_'+kind]=sum(int(alarm(r)) for r in sample)
            variants.append(row)
        for state in ('prior_off','A','B','C','D','initial','no_stop'):
            group=[r for r in rows if r['state']==state and expert in ('all',r['expert'])]
            if not group:continue
            z=dict(expert=expert,version=version,state=state,n=len(group),spl=round(mean(x['spl'] for x in group),6),
                   extra=sum(x['extra'] for x in group),verbatim=sum(x['quote']==1 for x in group))
            for s,y in enumerate(('fail','success')):
                part=[r for r in group if r['success']==s]
                z[y]=len(part)
                for field in ('alarm','early','terminal','first_stop'):
                    z[field+'_'+y]=sum(x[field] for x in part)
            out.append(z)
            if expert=='all':
                print(state,z['n'],z['extra'],'first here',z['first_stop_fail'],z['first_stop_success'])
    save(HERE/(prefix+'_branches.csv'),out)
    save(HERE/(prefix+'_rules.csv'),variants)
    save(OUT/(prefix+'_branches_rows.csv'),rows)

if __name__=='__main__':build(*sys.argv[1:])
