"""Dry-run each policy in prefix order against the recorded visual answers.

Requires the same sampling and question context as the recorded call. Counting
only the requested questions gives a per-policy workload without re-decoding.
"""
from collections import Counter, defaultdict
import json
from math import ceil
from statistics import mean, median
from cohorts import OUT, HERE, ROOT, GUARD, SAMPLE, now, read, sha, once
from meter import save_csv, describe, summary
from inputs import sp, windows
from observations import observe
from choices import alarm, requirements
from runtime import Monitor, decide, evidence_at
from stability import paired, totals


def events(p):
    if not p.is_file():
        return []
    return [q for q in map(json.loads,p.read_text().splitlines()) if 'job' in q]


class Archive:
    def __init__(self,key,phases):
        self.ok={}
        self.attempts=Counter()
        self.base=Counter()
        self.seconds=Counter()
        self.tokens=Counter()
        for phase in phases:
            for q in events(OUT/phase/(key+'.jsonl')):
                t=q['end']
                assert not q.get('cached_from')
                assert not q['ids'] or 0<=min(q['ids'])<=max(q['ids'])==t
                item=t if phase=='json_pass' else (t,q['job'])
                self.seconds[item]+=q['seconds']
                self.tokens[item]+=(q.get('usage') or {}).get('total_tokens',0)
                if phase=='json_pass':
                    self.base[t]+=1
                else:
                    ref=(t,q['job'])
                    self.attempts[ref]+=1
                    if 'error' not in q:
                        assert ref not in self.ok
                        self.ok[ref]=q

    def run(self,c,h,e,profile):
        calls=Counter(self.base)
        seconds=Counter({t:self.seconds[t] for t in self.base})
        tokens=Counter({t:self.tokens[t] for t in self.base})
        seen=set()
        def locate(ids,t,job):
            ref=(t,job)
            assert ref not in seen and t<=active and max(ids)==t
            seen.add(ref)
            q=self.ok[ref]
            assert ids==q['ids'], (job,t,ids,q['ids'])
            calls[active]+=self.attempts[ref]
            seconds[active]+=self.seconds[ref]
            tokens[active]+=self.tokens[ref]
            return q
        def ask(ids,t,job,prompt,context):
            q=locate(ids,t,job)
            assert q['context']==context
            return round(q['lp'].get('No',q['floor'])-q['lp'].get('Yes',q['floor']),5)
        def classify(t,ids):
            return dict(t=t,lp=locate(ids,t,'stage')['lp'])
        view=Monitor(c['instruction'],requirements(profile),ask,classify=classify)
        repeated={r['t']:r for r in e['repeat']}
        alarms=[]
        first_signals=None
        watch=[]
        scores=[]
        for j,w in enumerate(h):
            active=w['end']
            x=view.advance(w,c['actions'][w['start']:active],repeated.get(active))
            decision=decide(x,{'current':profile})['current']
            scores.append(decision['score'])
            if decision['alarm']:
                if first_signals is None:
                    first_signals=evidence_at(x)
                alarms.append(j)
            if decision['review']:
                watch.append(j)
        first=h[alarms[0]]['end'] if alarms else h[-1]['end']
        return dict(alarms=alarms,watch=watch,scores=scores,first_signals=first_signals,
                    requests=sum(calls.values()),
                    until_first=sum(count for t,count in calls.items() if t<=first),
                    service_s=round(sum(seconds.values()),4),
                    to_first_s=round(sum(v for t,v in seconds.items() if t<=first),4),
                    billed_tokens=sum(tokens.values()),
                    extra=sum(calls.values())-sum(self.base.values()))


def predict(c,bundle,profiles):
    h,e=bundle['windows'],bundle['extra']
    key=c['key']
    assert key==bundle['key']
    assert [(w['start'],w['end'],w['stop']) for w in h]==list(windows(c['actions']))
    archive=Archive(key,bundle['phases'])
    complete=list(observe(h,c,e))
    results={}
    for name,profile in profiles.items():
        # Each rule receives its own requested observations, not those from peers.
        r=archive.run(c,h,e,profile)
        assert r['alarms']==[j for j,x in enumerate(complete) if alarm(x,profile)], (name,key)
        assert r['watch']==[j for j,x in enumerate(complete) if x['base'] or alarm(x,profile)]
        results[name]=r
    return dict(key=key,windows=[dict(end=w['end'],stop=w['stop']) for w in h],
                decisions=results,elapsed=bundle['elapsed'],base=sum(archive.base.values()))


def apply():
    frozen=verify()
    seal=read(HERE/'paired_sealed.json')
    assert seal['plan']==frozen['plan']
    paths={}
    evidence={}
    target=OUT/'predictions'
    target.mkdir(exist_ok=True,parents=True)
    for j,(key,digest) in enumerate(seal['front'].items(),1):
        p=OUT/'rgb'/(key+'.json')
        assert sha(p)==digest
        expert={'S':'streamvln','A':'asena'}[key[0]]
        profiles={n:v[expert] for n,v in frozen['policies'].items()}
        f=target/(key+'.json')
        src=OUT/'readings'/(key+'.json')
        bundle=read(src)
        result=predict(read(p),bundle,profiles)
        raw=[src]+[OUT/phase/(key+'.jsonl') for phase in bundle['phases']]
        evidence[key]={str(file.relative_to(OUT)):sha(file) for file in raw if file.is_file()}
        if f.exists():
            assert read(f)==result
        else:
            once(f,result)
        paths[key]=sha(f)
        if j%50==0:
            print(now(),'decisions',j,flush=True)
    assert len(paths)==300
    once(HERE/'predictions.json',dict(when=now(),policy=sha(HERE/'frozen.json'),
                    cohort=sha(HERE/'paired_sealed.json'),files=paths,evidence=evidence))


def verify():
    frozen=read(HERE/'frozen.json')
    for name,digest in frozen['sources'].items():
        assert sha(ROOT/name)==digest, name
    assert frozen['plan']==sha(SAMPLE)
    return frozen


def score_paired():
    frozen=verify()
    seal=read(HERE/'paired_sealed.json')
    pred=read(HERE/'predictions.json')
    assert pred['policy']==sha(HERE/'frozen.json') and len(pred['files'])==300
    assert pred['cohort']==sha(HERE/'paired_sealed.json')
    assert set(pred['files'])==set(seal['truth'])==set(seal['front'])==set(pred['evidence'])
    for files in pred['evidence'].values():
        for name,digest in files.items():
            assert sha(OUT/name)==digest,name
    collection=defaultdict(list)
    raw=[]
    watches=[]
    accounts=[]
    pairs={}
    for k,d in pred['files'].items():
        fp=OUT/'predictions'/(k+'.json')
        assert sha(fp)==d
        assert sha(OUT/'scores'/(k+'.json'))==seal['truth'][k]
        p=read(fp)
        r=read(OUT/'scores'/(k+'.json'))
        assert p['key']==r['key']==k and r['seed']==100
        expert=r['expert']
        assert expert=={'A':'asena','S':'streamvln'}[k[0]]
        assert set(p['decisions'])==set(frozen['policies'])
        pair=(r['scene'],r['episode_id'],str(r['trajectory_id']))
        assert pairs.setdefault(k[1:],pair)==pair
        assert sha(OUT/'rgb'/(k+'.json'))==seal['front'][k]
        executed=[a for a in read(OUT/'rgb'/(k+'.json'))['actions'] if a!=0]
        i=dict(group='paired',key=k,scene=r['scene'],episode=r['episode_id'],expert=expert,
               success=int(r['success']),spl=float(r['spl']))
        for version,entry in p['decisions'].items():
            flags=[t in entry['alarms'] for t in range(len(p['windows']))]
            result=describe(i,p['windows'],flags)
            assert set(entry['alarms'])<=set(entry['watch'])
            observations=[j in entry['watch'] for j in range(len(p['windows']))]
            watches.append(dict(version=version,**describe(i,p['windows'],observations)))
            # Future commands are used solely in this post-scoring analysis.
            remain=executed[result['first']:] if result['alarm'] else []
            row=dict(version=version,**result,
                     remaining_actions=len(remain) if result['alarm'] else '',
                     remaining_forward=remain.count(1) if result['alarm'] else '',
                     **{k:entry[k] for k in ('requests','until_first','extra','service_s',
                                              'to_first_s','billed_tokens')})
            collection[expert,version].append(row)
            raw.append(row)
        requests=[]
        for phase in read(OUT/'readings'/(k+'.json'))['phases']:
            requests.extend(events(OUT/phase/(k+'.jsonl')))
        accounts.append(dict(key=k,expert=expert,elapsed=round(p['elapsed'],3),
            windows=len(p['windows']),actual_requests=len(requests),base=p['base'],
            errors=sum('error' in q for q in requests)))
    assert len(pairs)==len(set(pairs.values()))==150
    summary_rows=[]
    wide=[]
    stability=[]
    delta=[]
    for expert in ('asena','streamvln','combined'):
        def subset(name):
            if expert=='combined':
                return collection['asena',name]+collection['streamvln',name]
            return collection[expert,name]
        for name in frozen['policies']:
            rowset=subset(name)
            info=dict(expert=expert,version=name)
            entries=[r for r in watches if r['version']==name and
                     (expert=='combined' or expert==r['expert'])]
            wide.append(dict(**info,**totals(entries)))
            result=metrics(rowset)
            summary_rows.append(dict(**info,**result))
            if expert!='combined':
                print(expert,name,result['hit'],result['fail'],result['alert'],result['success'],
                      result['early_hit'],result['early_alert'],result['sr'],result['spl'],result['calls'])
            for other in ['v72','v82']:
                if name!=other:
                    delta.append(dict(**info,reference=other,**paired(subset(other),rowset)))
            for scene in sorted({r['scene'] for r in rowset}):
                other=[r for r in rowset if r['scene']!=scene]
                stability.append(dict(**info,omitted=scene,**summary(other)))
    for title,records in [('cases',raw),('metrics',summary_rows),('costs',accounts),
                          ('wide_metrics',wide),('wide_cases',watches),
                          ('changes',delta),('omissions',stability)]:
        save_csv(HERE/('paired_'+title+'.csv'),records)


def metrics(rows):
    advance=[r for r in rows if r['early'] and not r['success']]
    times=sorted(r['service_s'] for r in rows)
    return dict(**totals(rows),calls=round(sum(r['requests'] for r in rows)/len(rows),3),
                added=round(sum(r['extra'] for r in rows)/len(rows),3),
                call_seconds=round(mean(times),3),median_seconds=round(median(times),3),
                p90_seconds=round(times[ceil(.9*len(times))-1],3),
                until_first_seconds=round(mean(r['to_first_s'] for r in rows),3),
                tokens=round(mean(r['billed_tokens'] for r in rows),1),
                early_with_5_forward=sum(r['remaining_forward']>=5 for r in advance),
                success_with_5_forward=sum(r['success'] and r['early'] and
                                            r['remaining_forward']>=5 for r in rows),
                median_remaining_actions=median([r['remaining_actions'] for r in advance]) if advance else '',
                until_first=round(sum(r['until_first'] for r in rows)/len(rows),3))


if __name__=='__main__':
    import sys
    for name in sys.argv[1:]:
        {'predict':apply,'score':score_paired}[name]()
