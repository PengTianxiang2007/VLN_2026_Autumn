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

DEST = OUT/'efficiency'
METRICS = ('success','spl','steps','alarms','takeovers','rewrites','physical_takeovers',
           'releases','elapsed_seconds','native_calls','qwen_calls','qwen_input_tokens',
           'qwen_output_tokens','qwen_seconds','unique_frames','repeated_images',*c.METRICS)
HTTP = {}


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
    result=defaultdict(list)
    for group in GROUPS:
        source = ROOT/read(RUN/group/'candidate.json')['codex_reference']
        path = ROOT/'outputs'/source.relative_to(ROOT/'experiments')
        c.RAW, c.FOLDERS = path.parent, {group:path}
        tables = c.gather()
        expected = rows(RUN/group/'codex.csv')
        if {r['episode']:r['attempt'] for r in tables['episodes'] if r['status']=='scored'}!={k:v['attempt'] for k,v in expected.items()}:
            raise ValueError('Historical attempt mismatch: '+group)
        for name,data in tables.items():
            result[name].extend(dict(source='codex',**row) for row in data)
        print('Loaded reference',group,len(expected),flush=True)
    c.RAW, c.FOLDERS = OUT, {g:OUT/g for g in GROUPS}
    c.CACHE.clear()
    return result


def requests(episode):
    key = {k:episode[k] for k in ('group','episode','seed','attempt','status')}
    d = OUT/key['group']/'episodes'/key['episode']/key['attempt']
    if d not in HTTP:
        result=[]
        for f in sorted(d.glob('alarm-*/http.jsonl')):
            for r in c.records(f):
                result.append(dict(key,alarm=f.parent.name,utc=r['at'],stage=r['stage'],
                    exchange=r['exchange'],attempt_no=r['attempt'],http=r.get('http'),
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
        current,base=rows(RUN/g/'paired.csv'),rows(RUN/g/'codex.csv')
        valid=[]
        for k,r in current.items():
            b=base[k]
            if (r['before'],r['seed'])!=(b['before'],b['seed']) or abs(float(r['base_spl'])-float(b['base_spl']))>1e-6:
                raise ValueError('Reference mismatch')
            pair=dict(group=g,episode=k,seed=100,native_success=r['before'],native_spl=r['base_spl'])
            for label,obs in [('api',r),('codex',b)]:
                for col in ('success','spl','steps','alarms','takeovers','moves_each','moves',
                            'first_takeover_to_score_s','strategies','delay_steps','elapsed_s','attempt'):
                    pair[label+'_'+col]=obs[col]
            tables['paired'].append(pair)
            if all(index.get((label,g,k),{}).get('checks')=='ok' for label in ('api','codex')):
                valid.append(k)
        n=len(current)
        stats=dict(group=g,scored=n,total=GROUPS[g][2],paired_efficiency=len(valid))
        for label,source,success,spl in [('native',current,'before','base_spl'),('codex',base,'success','spl'),('api',current,'success','spl')]:
            count=sum(int(source[k][success]) for k in current)
            stats.update({label+'_success':count,label+'_sr':count/n if n else None,
                          label+'_spl':mean(float(source[k][spl]) for k in current) if n else None})
        tables['summary'].append(stats)
        for label in ('api','codex'):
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


def final_report(state,summary):
    marker=f"API V3-B 调度记录 {state['pid']}"
    if marker in (RUN/'README.md').read_text():
        return
    status='已完成' if state['phase']=='complete' else '已中断'
    title=f"{time.strftime('%Y-%m-%d %H:%M UTC',time.gmtime())} · {marker}，{status} {state['scored']}/500。"
    lines=[title]
    for r in summary:
        score=[]
        for key,label in [('native','原版'),('codex','Codex'),('api','API')]:
            if r['scored']:
                score.append(f"{label} {r[key+'_success']}/{r['scored']}（{r[key+'_sr']:.1%}），SPL {r[key+'_spl']:.4f}")
        line=r['group']+'。'+('。'.join(score) or '暂无评分')+'。'
        lines.append(line)
        with (RUN/r['group']/'README.md').open('a') as f:
            f.write('\n'+title+line+'\n')
    with (RUN/'README.md').open('a') as f:
        f.write('\n## '+'\n\n'.join(lines)+'\n')
    for path in [ROOT/'docs/STATUS.md',ROOT/'experiments/README.md',RUN.parent.parent/'README.md',RUN.parent/'README.md']:
        link=os.path.relpath(RUN/'README.md',path.parent)
        with path.open('a') as f:
            f.write(f'\n[自建 Harness 500 条]({link}) · {title}\n')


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
                    final_report(state,summary)
                    return
            if not args.watch or not Path('/proc',str(args.watch)).exists():
                break
            time.sleep(60)


if __name__=='__main__':
    main()
