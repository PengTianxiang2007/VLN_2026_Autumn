"""Meter only consumed requests using the unmodified v106 monitor and local stall."""
import csv,sys
from collections import Counter
from statistics import mean
from context_api import cohort,sources
from adapter import Responses, Monitor, requirements
from cues import BASE
from analysis_io import save


def profile(g,k,c):
    config=BASE[sources.expert(k)]
    src=sources.source(g,k)
    calls=sources.events(sources.DATA[g]/'json_pass'/(k+'.jsonl'))
    refs={(a['end'],a['job']) for a in calls}
    used=set()
    logged=Responses(g,k)
    def ask(ids,t,job,prompt,context):
        assert (t,job) not in used
        used.add((t,job))
        return logged.ask(ids,t,job,prompt,context)
    def classify(t,ids):
        used.add((t,'stage'))
        return logged.stage(t,ids)
    m=Monitor(c['instruction'],requirements(config),ask,classify=classify)
    repeats={z['t']:dict(z,revisit=255,anchor=None) for z in src['extra']['repeat']}
    for w in src['windows']:
        t=logged.active=w['end']
        m.advance(w,c['actions'][w['start']:t],repeats.get(t))
    for phase in ('binary','stage'):
        calls.extend(a for a in sources.events(sources.DATA[g]/phase/(k+'.jsonl'))
                     if (a['end'],a['job']) in used)
    return len(src['windows']),calls


def fresh(k):
    root=cohort.OUT
    record=cohort.read(root/'traces'/(k+'.json'))
    calls=sources.events(root/'json_pass'/(k+'.jsonl'))
    votes=cohort.read(root/'binary'/(k+'.json'))
    allowed={tuple(x) for x in votes['uses']['local']}
    calls.extend(a for a in sources.events(root/'binary'/(k+'.jsonl'))
                 if (a['end'],a['job']) in allowed)
    calls.extend(sources.events(root/'stage'/(k+'.jsonl')))
    return len(record['records']),calls


def partition(group):
    with open(cohort.HERE/f'support_cases_{group}.csv') as data:
        expected={r['key']:r for r in csv.DictReader(data) if r['version']=='M12'}
    counts=Counter()
    money=Counter()
    n=Counter()
    windows=Counter()
    entries=sources.fronts(group) if group!='F' else ((k,None) for k in expected)
    for k,c in entries:
        num,events=profile(group,k,c) if group!='F' else fresh(k)
        r=expected[k]
        assert len(events)==int(r['requests']),(k,len(events),r['requests'])
        assert abs(sum(a['seconds'] for a in events)-float(r['service_s']))<.002
        for category in (sources.expert(k),'both'):
            n[category]+=1
            windows[category]+=num
            for a in events:
                counts[category,a['job']]+=1
                money[category,a['job']]+=float(a['seconds'])
    rows=[]
    for expert in ('asena','streamvln','both'):
        total=sum(v for (e,j),v in money.items() if e==expert)
        for (ex,job),value in counts.items():
            if ex!=expert:continue
            seconds=money[ex,job]
            rows.append(dict(group=group,expert=ex,trajectories=n[ex],review_windows=windows[ex],
                        job=job,requests=value,service_s=round(seconds,4),
                        mean_calls=round(value/n[ex],3),mean_seconds=round(seconds/n[ex],3),
                        time_pct=round(100*seconds/total,3)))
    return rows


if __name__=='__main__':
    for group in sys.argv[1:]:
        if group=='F':assert (cohort.HERE/'both_sealed.json').exists()
        rows=partition(group)
        save(cohort.HERE/f'timing_{group}.csv',rows)
        print(group,[(r['job'],r['mean_calls'],r['time_pct']) for r in rows if r['expert']=='both'],flush=True)
