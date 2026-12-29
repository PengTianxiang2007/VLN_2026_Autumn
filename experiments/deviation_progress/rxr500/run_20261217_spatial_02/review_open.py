"""Development-only view of spatial signals, separated from inference."""
from context_queries import required,cohort,sources,evidence,stream,query,Opportunity,read
from analysis_io import labels
from policies import stage_scores
from detector import annotate
from collections import Counter
import sys


def merge(group,k,c,memory,rows,arm):
    cues=read(cohort.OUT/'cues'/group/(k+'.json'))
    assert len(cues)==len(rows)
    gate=Opportunity()
    history=[]
    for r,a in zip(rows,cues):
        t=r['t']
        assert t==a['t']
        prefix=c['actions'][:t]
        annotate(r,history,prefix)
        history.append(r)
        info=evidence(memory,r,prefix)
        r.update(a)
        r.update(info=info,extra=None,probe_s=0)
        r["eligible"]=gate.due(r,info,prefix)
        if not r["eligible"]:continue
        if group!='open' and not required(r,sources.expert(k),arm):continue
        file=cohort.OUT/'context'/group/arm/f'{k}-{t}.json'
        req=query(memory,info,prefix,arm)
        answer=read(file)
        assert answer['digest']==req['digest'] and answer['ids']==req['ids']
        value=stage_scores(answer)
        v=answer['lp']
        r.update(extra=dict(distance=value['distance'],error=value['error'],ahead=v[0]-v[1],
                            beyond=v[3]-max(v[0],v[1],v[2]),wrong=v[2]-max(v[0],v[1],v[3])),
                 probe_s=answer['seconds'],attempts=answer['attempts'])
    return rows


def open_records(arm):
    return {k:merge('open',k,c,m,r,arm) for k,c,m,r in stream('open')}


if __name__=='__main__':
    a=open_records(sys.argv[1])
    ref=labels('open')
    for k,rs in a.items():
        for r in rs:
            if not r['extra']:continue
            s=int(ref[k]['success'])
            if r['stop']:
                q=r['extra']['distance']
                if not r['alarm'] and not r['b'] and not (not s and not r['alarm']):continue
                print('STOP',k,s,int(r['alarm']),int(r['verified']),r['b'],round(q,2),r['near'],
                      r['proposal'],r['g'],r['final'],r['state'],int(r['info']['left']))
            elif r['b'] and (not s or r['alarm'] or r['info']['distinct_places']>=2):
                print('MOVE',k,s,int(r['alarm']),r['b'],round(r['extra']['error'],1),round(r['route'],1),
                      r['seg'],int(r['dual']),r['info']['repeated_visits'],r['info']['conflict_travel'])
