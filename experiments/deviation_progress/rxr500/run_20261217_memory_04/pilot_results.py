"""At fixed OpenNav transit decisions, score exact STOP questions actually used by each policy."""
from report import *
from functools import lru_cache
from proposal_rules import decide

@lru_cache(None)
def load(path):
    return json.loads(path.read_text())
@lru_cache(None)
def previous(v,phase,k):
    f=OUT/(v+'_'+phase)/('open_'+k)/'requests.jsonl'
    return [json.loads(x) for x in f.read_text().splitlines()]

def sources_for(phase,k,c,base):
    paid={}
    def get(key):
        if key in paid:return paid[key]
        if key=='stage_support':
            get('stage')
            p=load(OUT/('pilot-stage_'+phase)/(k+'.json'))['lp']
            return p['B']-max(p[x] for x in 'ACD')
        if key=='whole':
            z=previous('M39',base,k)[-1]
        elif key=='global':
            z=previous('M13-simple','confirm',k)[-1]
        else:
            z=load(OUT/('pilot-'+key+'_'+phase)/(k+'.json'))
        assert z.get('frames',z.get('ids'))[-1]==len(c['actions'])-1 and c['actions'][-1]==0
        paid[key]=z['margin'] if 'margin' in z else z['answer']
        return paid[key]
    return get,paid

def decisions(phases,variants,base):
    assert set(phases)<=set(['dev','screen','larger']) and base in ('dev','confirm')
    result={v:[] for v in variants}
    if set(variants)&{'M113','M114','M115','M160','M161','M162','M163'}:assert base=='confirm'
    for phase in phases:
        actual=phase if base=='dev' else 'confirm'
        scores={x['key']:x for x in score(actual,'M39')}
        for g,k,c in panel(phase):
            assert g=='open'
            x=scores[k]
            for v in variants:
                reader,bill=sources_for(phase,k,c,actual)
                stop=bool(x['stop'])
                reject=bool(decide(v,reader,x['proof']==x['goals'])) if stop else False
                early=x['early']
                alarm=int(bool(early or reject))
                if v=='M39':assert (alarm,reject)==(x['alarm'],bool(x['terminal']))
                result[v].append(dict(key=k,version=v,phase=phase,expert=x['expert'],success=x['success'],spl=x['spl'],
                    alarm=alarm,early=x['early'],terminal=int(reject),eligible=int(stop),
                    first=x['first'] if early else len(c['actions'])-1 if reject else '',
                    calls=x['calls']-int(stop)+len(bill),extra=len(bill)-int(stop),requests='+'.join(bill)))
    return result

def tables(phases,variants,base,name):
    result=decisions(phases,variants,base)
    summary=[]
    for v,rows in result.items():
        for exp in ('all','asena','streamvln'):
            group=[r for r in rows if exp in ('all',r['expert'])]
            info=dict(version=v,expert=exp,n=len(group),success=sum(x['success'] for x in group),
                      spl=round(mean(x['spl'] for x in group),6),calls=sum(x['calls'] for x in group),
                      extra=sum(x['extra'] for x in group))
            for s,what in enumerate(['hit','alert']):
                for attr in ('alarm','early','terminal'):
                    info[attr+'_'+what]=sum(r[attr] for r in group if r['success']==s)
            summary.append(info)
        a,b,d=summary[-3:]
        print(v,'n',a['n'],'SR',a['success'],'SPL',a['spl'],'hit,alert',a['alarm_hit'],a['alarm_alert'],
            'A',b['alarm_hit'],b['alarm_alert'],'S',d['alarm_hit'],d['alarm_alert'],
            'stop',a['terminal_hit'],a['terminal_alert'],'extra',a['extra'])
    save(HERE/(name+'_terminal.csv'),summary)
    save(OUT/(name+'_terminal_rows.csv'),[x for rr in result.values() for x in rr])
    return result
if __name__=='__main__':
    tables(sys.argv[2].split('+'),sys.argv[3:],sys.argv[1],sys.argv[1]+'_'+sys.argv[2].replace('+','_'))
