"""Confirm on the fresh OpenNav answers for exactly the questions that would be asked."""
from report import score,OUT,HERE,save,entries,panel
from statistics import mean
from collections import Counter
import json,sys

def replay(policies,transit):
    q={v:score('confirm',v) for v in ('M119','M39','M13-simple')}
    variants={(v,t):[] for v in policies for t in transit}
    variants_early={name:[row for phase in phases for row in score(phase,v)] for name,(v,phases) in transit.items()}
    for j,(g,k,c) in enumerate(panel('confirm')):
        assert g=='open'
        a,b,r=[q[v][j] for v in ('M119','M39','M13-simple')]
        assert a['early']==b['early'] and all(x['key']==k and x['success']==a['success'] for x in (a,b,r))
        end=(OUT/'M119_confirm'/('open_'+k)/'result.json')
        m=json.loads(end.read_text())['memory']
        z=m['progress'].get('arrival',{}).get('assessment')
        assert bool(z)==bool(a['stop'])
        assert bool(a['terminal'])==(z in ('substantial','incompatible'))
        answer=json.loads((OUT/'M13-simple_confirm'/('open_'+k)/'requests.jsonl').read_text().splitlines()[-1])
        for (v,t),records in variants.items():
            x=variants_early[t][j]
            assert x['key']==k and x['success']==a['success'] and x['calls']==a['calls']
            terminal=a['terminal'];extra=0
            if z=='uncertain' and v!='M119':
                extra=1
                terminal={'M135':b['terminal'],'M137':r['terminal'],'M138':int(answer['margin']>0)}[v]
            records.append(dict(key=k,expert=a['expert'],scene=a['scene'],transit=t,stop=v,
                success=a['success'],spl=a['spl'],early=x['early'],assessment=z,terminal=terminal,
                alarm=int(bool(x['early'] or terminal)),calls=a['calls']+extra,extra=extra))
    return variants

def compare(suffix,extra_transit):
    models={'M39':('M39',['confirm'])}
    for t in extra_transit:models[t]=(t,['dev','screen','larger'])
    versions=replay(['M119','M135','M137','M138'],models)
    rows=[]
    for (v,t),records in versions.items():
        for exp in ('all','asena','streamvln'):
            a=[r for r in records if exp in (r['expert'],'all')]
            result=dict(transit=t,stop=v,expert=exp,n=len(a),sr=sum(r['success'] for r in a),
                        spl=round(mean(r['spl'] for r in a),6),calls=sum(r['calls'] for r in a),extra=sum(r['extra'] for r in a))
            for s,side in enumerate(('hit','alert')):
                y=[r for r in a if r['success']==s]
                for mode in ('alarm','early','terminal'):result[mode+'_'+side]=sum(r[mode] for r in y)
            rows.append(result)
        print(t,v,'extra',rows[-3]['extra'],[(q['alarm_hit'],q['alarm_alert']) for q in rows[-3:]])
    save(HERE/('endpoint_confirmation_'+suffix+'.csv'),rows)
    save(OUT/('candidate_joins_'+suffix+'.csv'),[x for r in versions.values() for x in r])
if __name__=='__main__':compare(sys.argv[1],sys.argv[2:])
