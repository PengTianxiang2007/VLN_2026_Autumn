"""Where do successful and failed recordings first raise an alarm? No policies or thresholds."""
from report import HERE,OUT,score,save,read
from statistics import mean
from pathlib import Path
import json,sys

def examples(phase,v):
    assert phase in ('confirm','heldF')
    if phase=='heldF':assert (OUT/'heldF_sealed.json').exists()
    for x in score(phase,v):
        folder=OUT/(v+'_'+phase)/(x['group']+'_'+x['key'])
        m=json.loads((folder/'result.json').read_text())['memory']
        last=m['temporal'][-1];p=m['progress']
        end=p.get('arrival',{})
        answer=end.get('assessment')
        if answer:
            quote=end['goal'].strip(' ."').casefold()
            assert end['views']==last['views'] and end['frame']==last['end']
            assert bool(x['terminal'])==(answer in ('incompatible','substantial'))
            window=last['end']-last['views'][0]
            span=last['views'][0]<last['start']
            copied=bool(quote and quote in p['instruction'].casefold())
        else:
            answer='initial_stop' if x['stop'] else 'no_stop'
            assert not x['stop'] or len(m['temporal'])==1
            window=0;span=copied=False
        yield dict(expert=x['expert'],key=x['key'],success=x['success'],spl=x['spl'],
            early=x['early'],terminal=x['terminal'],alarm=x['alarm'],at_stop=x['terminal']*(1-x['early']),
            assessment=answer,quoted=int(copied),history=int(span),actions=window)

def build(group,phase,v):
    records=list(examples(phase,v))
    summary=[]
    for exp in ('all','asena','streamvln'):
        for what in ('nearby','substantial','incompatible','uncertain','initial_stop','no_stop'):
            a=[x for x in records if x['assessment']==what and exp in (x['expert'],'all')]
            if not a:continue
            row=dict(expert=exp,version=v,assessment=what,n=len(a),sr=sum(x['success'] for x in a),spl=round(mean(x['spl'] for x in a),6))
            for i,field in enumerate(('fail','success')):
                for mode in ('alarm','early','terminal','at_stop'):
                    row[mode+'_'+field]=sum(x[mode] for x in a if x['success']==i)
            row.update(quoted=sum(r['quoted'] for r in a),history=sum(r['history'] for r in a),mean_actions=round(mean(x['actions'] for x in a),3))
            summary.append(row)
    save(HERE/(group+'_'+v+'_stops.csv'),summary)
    for r in summary:
        if r['expert']=='all':print(r['assessment'],r['n'],'SR',r['sr'],'new',r['at_stop_fail'],r['at_stop_success'],'initial',r['early_fail'],r['early_success'])
if __name__=='__main__':build(*sys.argv[1:])
