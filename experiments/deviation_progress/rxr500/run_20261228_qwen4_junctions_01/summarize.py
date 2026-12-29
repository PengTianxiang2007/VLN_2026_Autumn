"""Collect only saved transcripts. Use recorded outcomes exclusively for offline scoring."""
import json,sys,statistics
from collections import Counter
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from dev_report import HERE,OUT,FOLDER,load,table,write,timeline,judge
from variants import BATCHES
SPLIT=load(HERE/'split.json')
BASE=HERE.with_name('run_20261228_qwen4_forkst500_01')
LABELS={r['tag']:r for r in table(BASE/'full/paired.csv') if r['variant']=='T'}

def source(phase,v):
    return FOLDER[v] if phase=='control' else OUT/phase/v

def collect(folder,v,tag):
    path=folder/tag
    d=load(path/'result.json')
    history=timeline(d)
    label=LABELS[tag]
    assert len(history)==int(label['checks']) and d['sha']==load(FOLDER['no_forks']/tag/'result.json')['sha']
    points=sorted({f['at'] for r in history for f in r.get('forks',[])})
    reject=sum(r['errors'].count('invalid_fork') for r in history)
    stats=Counter()
    for i in range(d['calls']):
        obj=load(path/f'call-{i:04d}.json')
        spec,answer=obj['input'],obj['answer']
        kind=spec['kind']
        stats[kind]+=1
        if kind in ('initial','segment'):
            stats['tokens']+=obj['tokens']
            stats['inp']+=obj['prompt_tokens']
            stats['msec']+=round(1000*obj['request_seconds'])
            if v not in FOLDER:
                prior=spec['data'].get('prior',{})
                assert set(prior)==({'last_fact','proof'} if kind=='segment' else set())
                assert all(set(f)=={'at'} and type(f['at'])==int for f in answer['forks'])
                assert spec['frames']==history[i]['views']
                assert [f for f in answer['forks'] if f['at'] in spec['frames']]==history[i]['forks']
                stats['emitted']+=len(answer['forks'])
        elif v not in FOLDER:
            assert kind in ('stage','approach') and (not isinstance(answer,dict) or 'forks' not in answer)
    fields=['initial','segment','stage','approach','tokens','inp','msec','emitted']
    assert stats['initial']==1 and stats['initial']+stats['segment']+stats['stage']==d['checks']
    return dict(tag=tag,variant=v,success=int(label['success']),spl=float(label['spl']),alarm=int(bool(d['first'])),early=int(d['early']),
                checks=d['checks'],calls=d['calls'],retries=d['technical_retries'],records=len(points),at=' '.join(map(str,points)),
                rejected=reject,**{k:stats[k] for k in fields})

def block(rows):
    total=Counter()
    for r in rows:
        total.update({k:int(v) for k,v in r.items() if k not in ['tag','variant','at','spl']})
    n=len(rows)
    win=total['initial']+total['segment']
    yes=total['success']
    rates={}
    for col in ['alarm','early']:
        rates[col+'_tp']=sum(int(r[col]) for r in rows if not int(r['success']))
        rates[col+'_fp']=sum(int(r[col]) for r in rows if int(r['success']))
        rates[col+'_recall']=rates[col+'_tp']/(n-yes) if n>yes else None
        rates[col+'_fpr']=rates[col+'_fp']/yes if yes else None
    return dict(variant=rows[0]['variant'],n=n,success=yes,failure=n-yes,sr=yes/n,spl=statistics.mean(float(r['spl']) for r in rows),
                records=total['records'],with_forks=sum(int(r['records'])>0 for r in rows),mean=total['records']/n,
                **rates,windows=win,tokens=total['tokens']/win,prompt=total['inp']/win,seconds=total['msec']/win/1000,
                **{k:total[k] for k in ('checks','calls','initial','segment','stage','approach','retries','rejected','emitted')})

def display(d):
    print(d['variant'],d['n'],d['success'],round(d['spl'],5),'marks',d['records'],'nonempty',d['with_forks'],
          'full',d['alarm_tp'],d['alarm_fp'],'early',d['early_tp'],d['early_fp'],'tok',round(d['tokens'],2),round(d['prompt'],2),'sec',round(d['seconds'],2),
          'retries',d['retries'],'invalid',d['rejected'],flush=True)

def read_anchors(name):
    rows=load(OUT/'audit'/(name+'.json'))
    items=(HERE/(name+'_review.txt')).read_text().strip().splitlines()
    assert len(rows)==len(items)
    for i,(row,line) in enumerate(zip(rows,items),1):
        n,positive,uncertain,note=line.split(' ',3)
        assert i==int(n)
        r=dict(clear=positive.replace('-','') if positive=='-' else positive,uncertain='' if uncertain=='-' else uncertain)
        assert not r['clear'] or any(judge(t,r).isdigit() for t in row['views']), (i,row)
        yield dict(index=i,**row,**r,note=note)

def review_anchors(phase,v,name):
    path=source(phase,v)
    quality=Counter()
    report=[]
    for ref in read_anchors(name):
        d=load(path/ref['tag']/'result.json')
        row=next(w for w in timeline(d) if ref['start']==w['start'])
        assert row['views']==ref['views']
        pts=sorted({f['at'] for f in row.get('forks',[])})
        labels=[judge(t,ref) for t in pts]
        if ref['clear']:
            quality['positive']+=1
            quality['located']+=int(any(x.isdigit() for x in labels))
            quality['marked_positive']+=bool(pts)
        elif ref['uncertain']:
            quality['uncertain']+=1
            quality['marked_uncertain']+=bool(pts)
        else:
            quality['negative']+=1
            quality['marked_negative']+=bool(pts)
        quality['ok']+=sum(x.isdigit() for x in labels)
        quality['unclear']+=labels.count('?')
        quality['wrong']+=labels.count('x')
        report.append({k:ref[k] for k in ['index','tag','start','end','clear','uncertain','note']}|dict(variant=v,marks=pts,results=labels))
    file=HERE/phase/(name+'_review_'+v+'.csv')
    write(file,report)
    return dict(variant=v,**{k:quality[k] for k in ('positive','located','marked_positive','negative','marked_negative','uncertain','marked_uncertain','ok','unclear','wrong')})

def main(phase):
    if phase=='control':panel,arms='all',list(FOLDER)
    else:
        assert load(OUT/phase/'status.json')['phase']=='complete'
        panel,arms=BATCHES[phase]
    target=HERE/phase
    target.mkdir(exist_ok=True)
    anchors=[]; totals=[]
    for v in arms:
        cache=target/('counts_'+v+'.csv')
        folder=source(phase,v)
        if cache.exists():
            rows=table(cache)
        else:
            with ThreadPoolExecutor(8) as group:
                rows=list(group.map(lambda k:collect(folder,v,k),SPLIT[panel]))
            write(cache,rows)
        assert sorted(i['tag'] for i in rows)==sorted(SPLIT[panel])
        if phase!='control':
            ref=load(target/'summary.json')[v]
            t=block(rows)
            assert all(t[k]==ref[src] for k,src in [('records','forks'),('alarm_tp','alarm_failure'),('early_fp','early_success'),('rejected','rejected')])
        for sub in ([panel] if phase!='control' else ['dev','valid','test','all']):
            keys=set(SPLIT[sub])
            summary=block([r for r in rows if r['tag'] in keys])
            display(summary)
            totals.append(dict(panel=sub,**summary))
        if panel=='valid' or phase=='control':
            record=review_anchors(phase,v,'valid');anchors.append(record);print('valid',record,flush=True)
    write(target/'metrics.csv',totals)
    if anchors:write(target/'blind.csv',anchors)
if __name__=='__main__':main(sys.argv[1])
