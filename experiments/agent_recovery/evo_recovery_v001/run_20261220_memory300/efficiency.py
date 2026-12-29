"""Paired, scored episodes only. No navigation process imports this file."""
import csv
import json
from datetime import datetime
from statistics import mean, median
from math import ceil
from report import HERE, OUT, BASE, NATIVE

TOOLS=('observe','memory','probe','move','handoff')



def lines(path):
    return [json.loads(s) for s in path.read_text().splitlines()] if path.exists() else []


def summarize(folder):
    r=json.loads((folder/'result.json').read_text())
    ds=r['decisions']
    row=dict(success=int(r['success']),spl=r['spl'],steps=r['steps'],external_steps=r['external_moves'],
             route_s=r['seconds'],alarms=len(ds),takeovers=r['takeovers'],probes=r['probes'],
             recovery_s=sum(d['control_seconds'] for d in ds),tools=0,tool_errors=0,
             images=0,usage_responses=0,api_wait_est_s=0.,input_tokens=0,output_tokens=0,
             reasoning_tokens=0,incomplete_attempts=0)
    row.update({k:0 for k in TOOLS})
    for i in range(1,len(ds)+1):
        tries=sorted((folder/f'alarm-{i:02d}').glob('try-*'))
        if not tries:
            raise ValueError(f'Missing session {folder} {i}')
        for t in tries:
            calls=[x for x in lines(t/'context.jsonl') if 'tool' in x]
            for c in calls:
                row['tools']+=1
                row[c['tool']]+=1
                row['images']+=len(c.get('images',[]))
                row['tool_errors']+=int('error' in c)
            usage=lines(t/'usage.jsonl')
            row['usage_responses']+=len(usage)
            if not usage or not any(c['tool']=='handoff' and c.get('result',{}).get('done') for c in calls):
                row['incomplete_attempts']+=1
            if not usage:
                continue
            start=datetime.fromisoformat(json.loads((t/'session.json').read_text())['started'])
            times=[datetime.fromisoformat(c['at']) for c in calls]
            for u in usage:
                end=datetime.fromisoformat(u['at'])
                # Each API response can contain multiple tool calls. Exclude all tool runtime.
                previous=max([start]+[x for x in times if start<=x<end])
                row['api_wait_est_s']+=(end-previous).total_seconds()
                start=end
                v=u['usage']
                for k in ('input_tokens','output_tokens'):
                    row[k]+=v[k]
                value=(v.get('output_tokens_details') or {}).get('reasoning_tokens')
                if value is None or row['reasoning_tokens'] is None:
                    row['reasoning_tokens']=None
                else:
                    row['reasoning_tokens']+=value
    return row


def collect(layer):
    first=BASE if layer=='control' else HERE.name+'_'+layer
    rows={}
    for d in [OUT/first]+([] if layer=='control' else sorted(OUT.glob(HERE.name+'_fill_'+layer+'_*'))):
        for p in sorted(d.glob('episodes/episode-*/scored.json')):
            key=p.parent.name[8:]
            if key not in rows:
                rows[key]=summarize(p.parent)
    return rows


def compare(a,b,keys):
    result={'n':len(keys),'metrics':{}}
    for k in next(iter(a.values())):
        pairs=[(a[i][k],b[i][k]) for i in keys if a[i][k] is not None and b[i][k] is not None]
        if not pairs:
            continue
        stats={'n':len(pairs)}
        for name,data in [('control',[x for x,y in pairs]),('ablated',[y for x,y in pairs]),
                          ('paired_delta',[y-x for x,y in pairs])]:
            stats[name]=dict(mean=mean(data),median=median(data),p90=sorted(data)[ceil(.9*len(data))-1])
        result['metrics'][k]=stats
    return result


if __name__=='__main__':
    a=collect('control')
    raw={i:summarize(NATIVE/('episode-'+i)) for i in a}
    assert len(raw)==100
    switch=json.loads((OUT/(HERE.name+'_fill_temporal_3')/'switch.json').read_text())
    previous=set(switch['prior_all_ids'])
    def group(layer,key):
        if layer=='control':
            return '普通分组1'
        if layer=='native':return 'StreamVLN R2'
        return '福利分组2' if layer=='temporal' and key in previous else '普通分组2'
    for layer in ('temporal','spatial','progress','fork_at'):
        b=collect(layer)
        common=sorted(a.keys()&b.keys(),key=int)
        if not common:
            continue
        groups={'all':common,'both_alerted':[i for i in common if a[i]['alarms'] and b[i]['alarms']],
                'both_successful':[i for i in common if a[i]['success'] and b[i]['success']]}
        if layer=='temporal':
            for label in ('福利分组2','普通分组2'):
                groups['ablated_'+label]=[i for i in common if group(layer,i)==label]
        summary={name:compare(a,b,keys) for name,keys in groups.items()}
        summary['native_vs_full']=compare(raw,a,common)
        summary['native_vs_removed']=compare(raw,b,common)
        if layer=='fork_at':
            spatial=collect('spatial')
            same=[i for i in common if i in spatial]
            summary['no_spatial_vs_at']=compare(spatial,b,same)
            summary['no_spatial_vs_at_both_alerted']=compare(spatial,b,[i for i in same if spatial[i]['alarms'] and b[i]['alarms']])
        dest=OUT/(HERE.name+'_'+layer)
        (dest/'efficiency.json').write_text(json.dumps(summary,indent=2)+'\n')
        with (dest/'efficiency.csv').open('w',newline='') as f:
            out=csv.DictWriter(f,fieldnames=['episode','variant','api_group',*next(iter(a.values()))])
            out.writeheader()
            for i in common:
                variants=[('native',raw),('control',a),(layer,b)]
                if layer=='fork_at' and i in spatial:
                    variants.append(('spatial',spatial))
                for name,rows in variants:
                    out.writerow(dict(episode=i,variant=name,api_group=group(name,i),**rows[i]))
        print(layer,{name:value['n'] for name,value in summary.items()})
