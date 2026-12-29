"""Does the repeat control behave alike when a valid STOP is already available?"""
from collections import defaultdict
import csv
import random
from statistics import mean
from stopping import HERE,compare,dump,table,describe,compact


def read_cases(section):
    selected=[]
    with (HERE/(section+'_paired.csv')).open() as f:
        for q in csv.DictReader(f):
            if int(q['study'])!=(3 if section=='initial' else 37):
                continue
            d={k:q[k] for k in ('scene','eid')}
            for k in ('seed','near','prefix','repeat','history','cold','native'):
                if q.get(k):
                    d[k]=int(q[k])
                    if k not in ('seed','near'):
                        d[k+'_spl']=float(q[k+'_spl'])
            assert d['seed']==100 and d['near']==int(float(q['start_m'])<3.)
            d['diff']=d['prefix']-d['repeat']
            selected.append(d)
    assert len(selected)==len({r['eid'] for r in selected})==(60 if section=='initial' else 106)
    return selected


def audit(rows):
    by=defaultdict(lambda:defaultdict(list))
    for r in rows:by[r['scene']][r['near']].append(r['diff'])
    output={}
    for name,key in [('near',1),('moving',0)]:
        rr=[r for r in rows if r['near']==key]
        output[name]=compare(rr,'repeat','prefix',ci=True)
        output[name].update(native=describe(rr,'native'),cold=describe(rr,'cold'))
        print(name,compact(output[name]['method']),compact(output[name]['base']),
              output[name]['win'],output[name]['loss'],output[name]['p_scene'])
    differences=[]
    for scene,q in sorted(by.items()):
        if not q[1] or not q[0]:
            continue
        differences.append(dict(scene=scene,near=len(q[1]),moving=len(q[0]),
            near_gap=mean(q[1]),moving_gap=mean(q[0]),difference=mean(q[1])-mean(q[0])))
    vals=[q['difference'] for q in differences]
    assert len(vals)>1
    rng=random.Random(26012)
    boot=sorted(mean(rng.choices(vals,k=len(vals))) for _ in range(10000))
    output['within_scene']=dict(n=len(vals),mean=mean(vals),ci95=[boot[249],boot[9749]])
    output['all_unadjusted']=output['near']['delta_sr']-output['moving']['delta_sr']
    print(output['within_scene'])
    return output,differences


if __name__=='__main__':
    data={}
    by=[]
    for tag in ('initial','followup'):
        results,scenes=audit(read_cases(tag))
        data[tag]=results
        by.extend(dict(stage=tag,**row) for row in scenes)
    dump(HERE/'distance.json',data)
    table(HERE/'distance.csv',by)
