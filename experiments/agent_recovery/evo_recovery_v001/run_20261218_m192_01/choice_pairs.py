"""Compare the first real selection at the same development prefix; never score imagined outcomes."""
from collections import Counter
import csv
from pairs import HERE,OUT,read,events,write


def load(name):
    with (HERE/(name+'_alerts.csv')).open() as f:
        rows={(x['expert'],x['episode']):x for x in csv.DictReader(f)}
    if len(rows)!=44 or any(r['prefix_match']!='1' for r in rows.values()):
        raise ValueError('Score and verify all development pairs first')
    return rows


def first(row):
    path=OUT/(row['run']+'-'+row['expert'])/('episode-'+row['episode'])
    seen=[]
    chosen=None
    for e in events(path):
        k=e['kind']
        if k=='proposal':
            seen.append((k,e['option'],e['frame'],e['plan']))
        if k=='inference' and e['job']!='invalid_response':
            if e['job']=='choose':
                data=e['data']
                for label,spec in data['options'].items():
                    if label=='A':
                        assert 'actions' in spec
                    elif row['run']=='hidden-dev':
                        assert 'actions' not in spec
                    else:
                        spec.pop('actions')
                seen.append((k,'choose',e['frames'],data))
                chosen=e['answer']['choice']
            else:
                seen.append((k,e['job'],e['frames'],e['data'],e['answer']))
        if k=='locked':
            seen.append((k,e['target'],e['frames'],e['release']))
        if k=='selection':
            assert chosen
            return seen,e['frame'],e['option'],chosen
    return seen,None,None,None


if __name__=='__main__':
    names=['H4','H9','hidden']
    runs=[load(n) for n in names]
    assert all(set(run)==set(runs[0]) for run in runs)
    rows=[]
    for expert,eid in sorted(runs[0]):
        cases=[r[expert,eid] for r in runs]
        assert len({(c['base'],c['before'],c['seed']) for c in cases})==1
        choices=[first(c) for c in cases]
        prefix,frame,_,_=choices[0]
        same=all(input_rows==prefix and at==frame for input_rows,at,_,_ in choices)
        line=dict(expert=expert,episode=eid,seed=cases[0]['seed'],base_success=cases[0]['before'],
                  first_selection_frame=frame,matched=int(same))
        for label,c,(_,at,actual,proposal) in zip(names,cases,choices):
            line[label+'_suggestion']=proposal
            line[label+'_first']=actual
            line[label+'_success']=c['after']
            line[label+'_spl']=c['spl']
        rows.append(line)
    print('Same prefix including all real plans:',Counter((x['matched'],x['first_selection_frame'] is not None)for x in rows))
    for other in names[1:]:
        comparison=[r for r in rows if r['matched'] and r['first_selection_frame'] is not None]
        different=[r for r in comparison if r['H4_first']!=r[other+'_first']]
        print(other, 'choices changed', len(different),'of',len(comparison),
              'outcomes on all matched selections',Counter((r['H4_success'],r[other+'_success']) for r in comparison),
              'on changes',Counter((r['H4_success'],r[other+'_success']) for r in different))
    write(HERE/'first_selection.csv',rows)
