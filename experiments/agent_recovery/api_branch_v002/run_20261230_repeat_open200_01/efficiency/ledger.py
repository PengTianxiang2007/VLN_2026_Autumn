"""Stream the paired navigation and efficiency tables independently of the agent."""
import argparse
from collections import Counter, defaultdict
import csv
import fcntl
import json
import os
from pathlib import Path
from statistics import mean,median
import sys
import time
import traceback
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from prepare import ABL, GROUPS, HERE as RUN, OUT, ROOT, read
sys.path.insert(0,str(ABL/'efficiency'))
import collect as c
sys.path.insert(0,str(ROOT))
from core.evo_recovery.attempt_timing import timed_attempt

c.parse_attempt = timed_attempt(c.parse_attempt)

DEST = OUT/'efficiency'
METRICS = ('success','spl','steps','alarms','takeovers','rewrites','physical_takeovers',
           'releases','elapsed_seconds','native_calls','qwen_calls','qwen_input_tokens',
           'qwen_output_tokens','qwen_seconds','unique_frames','repeated_images',*c.METRICS)
HTTP = {}


# Keep all of the baseline consistency checks. On a repeated confirmed deviation
# the correct two-stage trace has neither a select turn nor a choose_recovery call.
baseline_alarm=c.collect_alarm
def collect_alarm(tables,ident,folder,decision,schedule,issues):
    previous=sum(x['verdict']=='deviation' for x in tables['alarms'])
    offset=len(tables['stages'])
    flags=set()
    baseline_alarm(tables,ident,folder,decision,schedule,flags)
    row=tables['alarms'][-1]
    repeated=row['verdict']=='deviation' and previous>=1
    row.update(confirmed_deviations=previous+int(row['verdict']=='deviation'),direct=int(repeated))
    if ident['status']=='scored':
        stages=tables['stages'][offset:]
        if repeated:
            if ([r['stage'] for r in stages]==['review','execute']
                and all(r['stage_status']=='completed' for r in stages)
                and row['strategy']=='takeover' and row['choose_recovery']==0
                and decision.get('choice',{}).get('reason')=='repeat_deviation'):
                flags.discard('stage_coverage')
            else:flags.add('invalid_direct_takeover')
        if bool(c.read(folder/'routing.json').get('direct'))!=repeated:flags.add('repeat_count')
    issues.update(flags)
c.collect_alarm=collect_alarm


def rows(path):
    if not path.exists():
        return {}
    with path.open() as f:
        data = list(csv.DictReader(f))
    index = {r['episode']:r for r in data}
    if len(data)!=len(index) or any(r['seed']!='100' for r in data):
        raise ValueError('Unpaired ID or seed')
    return index


def history():
    c.RAW, c.FOLDERS = OUT, {g:OUT/g for g in GROUPS}
    return {}


def requests(episode):
    key = {k:episode[k] for k in ('group','episode','seed','attempt','status')}
    d = OUT/key['group']/'episodes'/key['episode']/key['attempt']
    if d not in HTTP:
        result=[]
        for f in sorted(d.glob('alarm-*/http.jsonl')):
            routes={(r['exchange'],r['attempt']):r['route'] for r in c.records(f.parent/'routes.jsonl')}
            for r in c.records(f):
                result.append(dict(key,alarm=f.parent.name,utc=r['at'],stage=r['stage'],
                    exchange=r['exchange'],attempt_no=r['attempt'],http=r.get('http'),
                    route=routes.get((r['exchange'],r['attempt'])),
                    error=r.get('error'),bytes=r.get('bytes'),seconds=r['seconds']))
        if key['status'] in ('scored','interrupted'):
            HTTP[d]=result
        return result
    return HTTP[d]


def compare(tables):
    index={}
    for name in ('stages','alarms','episodes'):
        for r in tables[name]:
            r['repeated_images']=r['images']-r['unique_frames']
            if name=='episodes' and r['status']=='scored':
                index[r['source'],r['group'],r['episode']]=r
    for g in GROUPS:
        current=rows(RUN/g/'paired.csv')
        base=read(RUN/g/'native.json')['episodes']
        valid=[]
        for k,r in current.items():
            b=base[k]
            if int(r['before'])!=b['success'] or abs(float(r['base_spl'])-b['spl'])>1e-6:
                raise ValueError('Reference mismatch')
            tables['paired'].append(dict(group=g,subset='OpenNav-100',**r))
            if index.get(('api',g,k),{}).get('checks')=='ok':
                valid.append(k)
        n=len(current)
        stats=dict(group=g,scored=n,total=GROUPS[g][2],paired_efficiency=len(valid))
        for label,source,success,spl in [('native',current,'before','base_spl'),('api',current,'success','spl')]:
            count=sum(int(source[k][success]) for k in current)
            stats.update({label+'_success':count,label+'_sr':count/n if n else None,
                          label+'_spl':mean(float(source[k][spl]) for k in current) if n else None})
        tables['summary'].append(stats)
        for label in ('api',):
            data=[index[label,g,k] for k in valid]
            row=dict(group=g,source=label,n=len(valid))
            for metric in METRICS:
                values=[r[metric] for r in data if r[metric] is not None]
                row['mean_'+metric]=c.number(mean(values)) if values else None
                row['sum_'+metric]=c.number(sum(values)) if values else None
            tables['efficiency'].append(row)
            for stage in c.STAGES:
                ss=[r for r in tables['stages'] if r['group']==g and r['episode'] in valid and
                    r['source']==label and r['status']=='scored' and r['stage']==stage]
                info=dict(group=g,source=label,stage=stage,n=len(ss),**c.totals(ss))
                for k in ('stage_seconds','input_tokens','tool_calls','model_usage_events'):
                    values=[r[k] for r in ss]
                    info['mean_'+k]=c.number(mean(values)) if values else None
                    info['median_'+k]=c.number(median(values)) if values else None
                tables['stage_summary'].append(info)


def emit(ref,state):
    tables=defaultdict(list)
    for name,data in ref.items():
        tables[name].extend(data)
    current=c.gather()
    for name,data in current.items():
        tables[name].extend(dict(source='api',**r) for r in data)
    for r in current['episodes']:
        tables['http'].extend(requests(r))
    compare(tables)
    flags=[(r['source'],r['group'],r['episode'],r['checks']) for r in tables['episodes']
           if r['status']=='scored' and r['checks']!='ok']
    concurrency=c.read(OUT/'concurrency.json')
    snap=dict(utc=time.strftime('%FT%TZ',time.gmtime()),pid=os.getpid(),phase=state.get('phase','pending'),
              scored=state.get('scored',0),paired=len(tables['paired']),audit_flags=flags,
              attempts=dict(Counter(r['status'] for r in current['episodes'])),
              api={k:concurrency.get(k) for k in ('active','peak','cap','rate_signals')},
              http_counts=dict(Counter(str(r['http'] or r['error']) for r in tables['http'])))
    tmp=DEST/'efficiency.zip.tmp'
    with ZipFile(tmp,'w',compression=ZIP_DEFLATED,compresslevel=2) as z:
        for name in ('summary','paired','efficiency','stage_summary','episodes','alarms','stages',
                     'model_usage','http','tools','qwen'):
            data=c.as_csv(tables[name])
            p=DEST/(name+'.tmp')
            p.write_bytes(data)
            p.replace(DEST/(name+'.csv'))
            z.writestr(name+'.csv',data)
        raw=json.dumps(snap,ensure_ascii=False,indent=2)+'\n'
        z.writestr('snapshot.json',raw)
        z.write(HERE/'README.md','README.md')
    tmp.replace(DEST/'efficiency.zip')
    (DEST/'snapshot.tmp').write_text(raw)
    (DEST/'snapshot.tmp').replace(DEST/'snapshot.json')
    print(snap['utc'],snap['phase'],snap['paired'],'flagged',len(flags),snap['http_counts'],flush=True)
    return tables['summary']


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('--watch',type=int)
    args=parser.parse_args()
    DEST.mkdir(exist_ok=True,parents=True)
    with (DEST/'writer.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        refs=history()
        while True:
            state=c.read(OUT/'status.json')
            complete=state.get('phase') in ('complete','interrupted') and state.get('pid')==args.watch
            try:
                summary=emit(refs,state)
            except Exception:
                if not args.watch or complete:
                    raise
                traceback.print_exc()
            else:
                if complete:
                    return
            if not args.watch or not Path('/proc',str(args.watch)).exists():
                break
            for _ in range(30):
                time.sleep(2)
                state=c.read(OUT/'status.json')
                if state.get('phase') in ('complete','interrupted') and state.get('pid')==args.watch:
                    break


if __name__=='__main__':
    main()
