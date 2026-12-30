"""Read-only efficiency ledger for the three live ablations and archived full V3-B."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import argparse
import csv
import fcntl
import io
import json
import math
import os
import re
import statistics
import time
import traceback
import zipfile

HERE = Path(__file__).resolve().parent
RUN = HERE.parent
ROOT = RUN.parents[3]
RAW = ROOT/'outputs'/RUN.relative_to(ROOT/'experiments')
OUT = RAW/'efficiency'
ARMS = ('no_spatiotemporal','no_progress','neither')
BASE = 'full_b'
FOLDERS = {BASE:RAW.parent/'run_20261229_v3_prompt_01/b_full', **{g:RAW/g for g in ARMS}}
STAGES = ('review','select','execute')
TOOLS = ('observe','turn','forward','choose_recovery','handoff')
TOKENS = dict(input_tokens='inputTokens',cached_input_tokens='cachedInputTokens',
              cache_write_input_tokens='cacheWriteInputTokens',output_tokens='outputTokens',
              reasoning_output_tokens='reasoningOutputTokens',total_tokens='totalTokens')
COUNTS = ('model_usage_events','tool_calls','tool_errors',*TOOLS,'images','observe_images',
          'motion_images','movement_steps',*TOKENS,'uncached_input_tokens')
METRICS = (*COUNTS,'stage_seconds')
CACHE = {}


def read(p):
    return json.loads(p.read_bytes()) if p.is_file() else {}


def records(p):
    if not p.is_file():
        return
    with p.open('rb') as f:
        for line in f:
            if line.endswith(b'\n') and line.strip():
                yield json.loads(line)


def number(v):
    return round(v,5) if isinstance(v,float) else v


def totals(rows):
    return {k:number(sum(r[k] for r in rows)) for k in METRICS}


def usage_rows(ident,folder,issues):
    # Usage.total belongs to one thread across three turns. Count only fresh increments.
    prev = {k:0 for k in TOKENS}
    for seq,r in enumerate(records(folder/'usage.jsonl'),1):
        u=r.get('usage') or {}
        if not u.get('total'):
            issues.add('missing_total')
            continue
        now={k:u['total'].get(src,0) for k,src in TOKENS.items()}
        if now==prev:
            continue
        delta={k:now[k]-prev[k] for k in TOKENS}
        prev=now
        if any(v<0 for v in delta.values()):
            issues.add('nonmonotonic_usage')
        if not u.get('last') or any(delta[k]!=u['last'].get(src,0) for k,src in TOKENS.items()):
            issues.add('delta_differs_from_last')
        if delta['total_tokens']!=delta['input_tokens']+delta['output_tokens']:
            issues.add('total_mismatch')
        delta['uncached_input_tokens']=delta['input_tokens']-delta['cached_input_tokens']
        yield dict(ident,stage=r['stage'],sequence=seq,utc=r['at'],**delta,
                   cumulative_input_tokens=now['input_tokens'],cumulative_total_tokens=now['total_tokens'])


def extract_tools(ident,folder,issues):
    seen=set()
    for path in [folder/'observations.jsonl',folder/'recovery/context.jsonl']:
        for t in records(path):
            stage=t.get('stage','review')
            key=(stage,t['call_id'])
            if key in seen:
                issues.add('duplicate_call_id')
                continue
            seen.add(key)
            frames=[int(re.match(r'F(\d+)',label)[1]) for label in t.get('images',[])]
            result=t.get('result') or {}
            args=t.get('arguments') or {}
            args=args if isinstance(args,dict) else {}
            requested=args.get('frames') or []
            if not isinstance(requested,list):requested=[]
            name=t['tool']
            yield dict(ident,stage=stage,sequence=len(seen),utc=t['at'],tool=name,call_id=t['call_id'],
                       failed=int('error' in t),requested_frames=' '.join(map(str,requested)),
                       returned_frames=' '.join(map(str,frames)),images=len(frames),
                       direction=args.get('direction'),requested_count=args.get('count'),
                       movement_steps=result.get('attempts',0) if name in ('turn','forward') else 0,
                       frame_after=result.get('frame'),choice=result.get('mode'))


def unique_images(tools):
    return len({f for t in tools for f in t['returned_frames'].split()})


def collect_alarm(tables,ident,folder,decision,schedule,issues):
    snapshot=read(folder/'snapshot.json')
    review=read(folder/'review.json')
    choice=read(folder/'handoff.json')
    verdict=decision.get('verdict',review.get('verdict'))
    strategy=decision.get('strategy') or choice.get('strategy') or ('release' if verdict=='false_alarm' else None)
    key=dict(ident,alarm=folder.name,verdict=verdict,strategy=strategy)
    turns=list(records(folder/'turns.jsonl'))
    uses=list(usage_rows(key,folder,issues))
    tools=list(extract_tools(key,folder,issues))
    tables['model_usage'].extend(uses)
    tables['tools'].extend(tools)
    stages=[]
    for stage in STAGES:
        events=[r for r in turns if r['stage']==stage]
        u=[r for r in uses if r['stage']==stage]
        t=[r for r in tools if r['stage']==stage]
        if not events and not u and not t:
            continue
        start=next((r for r in events if r['status']=='started'),{})
        end=next((r for r in events if r['status']!='started'),{})
        if end and end.get('calls')!=len(t):
            issues.add('tool_count')
        if end.get('status')=='completed' and not u:
            issues.add('usage_missing')
        bytool=Counter(x['tool'] for x in t)
        if set(bytool)-set(TOOLS):
            issues.add('unknown_tool')
        tokens={k:sum(x[k] for x in u) for k in (*TOKENS,'uncached_input_tokens')}
        # The broker commits one event after each completed turn, in lane order.
        broker=next(schedule,{}) if end.get('status')=='completed' else {}
        if broker and (broker['stage']!=stage or broker['calls']!=len(t)):
            issues.add('scheduler_mismatch')
            broker={}
        row=dict(key,stage=stage,stage_status=end.get('status','open'),start_utc=start.get('at'),
                 end_utc=end.get('at'),stage_seconds=end.get('elapsed_s',0),thread=start.get('thread'),
                 turn_id=start.get('turn'),model=start.get('model'),effort=start.get('effort'),
                 start_concurrency=broker.get('start_concurrency'),broker_seconds=broker.get('seconds'),
                 model_usage_events=len(u),tool_calls=len(t),reported_calls=end.get('calls'),
                 tool_errors=sum(x['failed'] for x in t),**{k:bytool[k] for k in TOOLS},
                 images=sum(x['images'] for x in t),unique_frames=unique_images(t),
                 observe_images=sum(x['images'] for x in t if x['tool']=='observe'),
                 motion_images=sum(x['images'] for x in t if x['tool'] in ('turn','forward')),
                 movement_steps=sum(x['movement_steps'] for x in t),**tokens)
        stages.append(row)
    tables['stages'].extend(stages)
    if ident['status']=='scored':
        expected=['review'] if strategy=='release' else list(STAGES)
        if [r['stage'] for r in stages]!=expected or any(r['stage_status']!='completed' for r in stages):
            issues.add('stage_coverage')
        if len({r['thread'] for r in stages})!=1:
            issues.add('thread_mismatch')
        if sum(r['movement_steps'] for r in stages)!=len(decision.get('moves',[])):
            issues.add('movement_count')
    alarm=snapshot.get('alarm_frame')
    pause=snapshot.get('frame')
    tables['alarms'].append(dict(key,alarm_frame=alarm,pause_frame=pause,
        delay_steps=pause-alarm if pause is not None and alarm is not None else None,
        stop=snapshot.get('proposed_stop'),handoff_frame=decision.get('handoff_at'),
        control_seconds=decision.get('control_seconds'),unique_frames=unique_images(tools),**totals(stages)))


def parse_attempt(group,attempt,scored,fail,sched,now):
    tables=defaultdict(list)
    issues=set()
    ep=attempt.parent.name
    start=read(attempt/'start.json')
    state='scored' if scored else 'interrupted' if fail else 'running' if Path('/proc',str(start.get('pid',-1))).is_dir() else 'unfinished'
    result=scored.get('result',{})
    if scored and (result['episode_id']!=ep or result['seed']!=100):
        raise ValueError('Unexpected identity '+str(attempt))
    key=dict(group=group,episode=ep,seed=100,attempt=attempt.name,status=state)
    lane=start.get('lane')
    # Match the exact simulator lane; a resident can serve multiple episodes in turn.
    sched=sched.get((lane,ep),[])
    turns=iter(x for x in sched if x['event']=='turn')
    decisions={v['alarm']:v for v in result.get('decisions',[])}
    folders=sorted(attempt.glob('alarm-*'))
    if scored and set(decisions)!={p.name for p in folders}:
        issues.add('alarm_coverage')
    for f in folders:
        collect_alarm(tables,key,f,decisions.get(f.name,{}),turns,issues)
    first=None
    resume=[]
    last_frame=0
    for ev in records(attempt/'events.jsonl'):
        if ev['kind']=='inference' and 'input_tokens' in ev:
            tables['qwen'].append(dict(key,job=ev['job'],frame=ev['frame'],seconds=ev['elapsed'],
                frame_ids=' '.join(map(str,ev['frames'])),images=len(ev['frames']),
                input_tokens=ev['input_tokens'],output_tokens=ev['output_tokens']))
        elif ev['kind']=='expert_acquired' and ev.get('resume'):
            resume.append(ev['elapsed'])
        elif ev['kind']=='observation':
            last_frame=ev['frame']
        elif ev['kind']=='takeover' and first is None:
            first=ev['seconds']
    alarms=tables['alarms']
    q=tables['qwen']
    elapsed=result.get('seconds',max(0,fail.get('end',now)-start.get('start',now)))
    takeovers=[a for a in alarms if a['strategy'] in ('rewrite','takeover')]
    if scored and len(takeovers)!=result['takeovers']:
        issues.add('takeover_coverage')
    row=dict(key,worker=start.get('worker'),lane=lane,start_utc=start.get('utc'),
             success=result.get('success'),spl=result.get('spl'),steps=result.get('steps',last_frame),
             elapsed_seconds=number(elapsed),first_takeover_to_end_s=number(elapsed-first) if first is not None else None,
             expert_open_after_handoff_s=number(sum(resume)) if group!=BASE else None,
             resume_queued_s=number(sum(x['queued_s'] for x in sched if x['event']=='resume')) if lane else None,
             native_calls=result.get('native_calls'),alarms=len(alarms),takeovers=len(takeovers),
             releases=sum(a['strategy']=='release' for a in alarms),
             rewrites=sum(a['strategy']=='rewrite' for a in alarms),
             physical_takeovers=sum(a['strategy']=='takeover' for a in alarms),
             unique_frames=unique_images(tables['tools']),**totals(alarms),
             qwen_calls=len(q),qwen_images=sum(x['images'] for x in q),
             qwen_input_tokens=sum(x['input_tokens'] for x in q),qwen_output_tokens=sum(x['output_tokens'] for x in q),
             qwen_seconds=number(sum(x['seconds'] for x in q)),failure=fail.get('error'),
             checks='|'.join(sorted(issues)) or ('ok' if scored else 'partial'))
    tables['episodes'].append(row)
    return tables


def gather():
    tables=defaultdict(list)
    sched=defaultdict(list)
    for event in records(RAW/'scheduling.jsonl'):
        sched[event.get('lane'),event.get('episode')].append(event)
    now=time.time()
    for group,root in FOLDERS.items():
        for episode in sorted((root/'episodes').iterdir()):
            if not episode.is_dir():
                continue
            done=read(episode/'scored.json')
            for a in sorted(episode.glob('attempt-*')):
                if a not in CACHE:
                    if not (a/'start.json').is_file():
                        continue
                    score=done if done.get('attempt')==a.name else {}
                    failure=read(a/'failure.json')
                    entry=parse_attempt(group,a,score,failure,sched,now)
                    if (score or failure) and entry['episodes'][0]['checks'] in ('ok','partial'):
                        CACHE[a]=entry
                else:
                    entry=CACHE[a]
                for name,rows in entry.items():
                    tables[name].extend(rows)
    return tables


def summarize(tables):
    for name in ('stages','alarms','episodes'):
        for r in tables[name]:
            r['repeated_images']=r['images']-r['unique_frames']
    done=[r for r in tables['episodes'] if r['status']=='scored' and r['checks']=='ok']
    index={(r['group'],r['episode'],r['seed']):r for r in done}
    if len(index)!=len(done):
        raise ValueError('More than one official score per attempt identity')
    keys=set(index)
    full={r['episode']:r for r in done if r['group']==BASE}
    with (RUN/'full_b.csv').open() as f:
        fixed={r['episode']:r['attempt'] for r in csv.DictReader(f)}
    if len(full)!=100 or fixed!={i:r['attempt'] for i,r in full.items()}:
        raise ValueError('Historical V3-B coverage')
    pairs=[]
    for row in done:
        g,i=row['group'],row['episode']
        if g==BASE:
            continue
        ref=full[i]
        pair=dict(group=g,episode=i,seed=row['seed'])
        for name in ('success','spl','steps','alarms','takeovers','elapsed_seconds',*METRICS,
                     'qwen_input_tokens','qwen_output_tokens','qwen_seconds'):
            pair['ablation_'+name]=row[name]
            pair['full_b_'+name]=ref[name]
            pair['delta_'+name]=number(row[name]-ref[name])
        pairs.append(pair)
    tables['paired']=pairs
    for group in FOLDERS:
        selected=[r for r in done if r['group']==group]
        n=len(selected)
        ref=[full[r['episode']] for r in selected]
        for tag,rows in [('observed',selected)]+([('full_b_matched',ref)] if group!=BASE else []):
            summary=dict(group=group,source=tag,n=n,with_alarms=sum(bool(r['alarms']) for r in rows),
                         with_takeovers=sum(bool(r['takeovers']) for r in rows))
            for name in ('alarms','takeovers','releases','rewrites','physical_takeovers',*METRICS,
                         'unique_frames','repeated_images','elapsed_seconds','qwen_calls','qwen_input_tokens',
                         'qwen_output_tokens','qwen_seconds','native_calls','resume_queued_s'):
                values=[r[name] for r in rows if r[name] is not None]
                summary[name]=number(sum(values)) if values else None
                summary['mean_'+name]=number(statistics.mean(values)) if values else None
            summary['cached_fraction']=number(summary['cached_input_tokens']/summary['input_tokens']) if summary['input_tokens'] else None
            tables['summary'].append(summary)
        for stage in STAGES:
            rows=[r for r in tables['stages'] if r['group']==group and r['stage']==stage and
                  r['status']=='scored' and (group,r['episode'],r['seed']) in keys]
            line=dict(group=group,stage=stage,n=len(rows),**totals(rows))
            for name in ('tool_calls','model_usage_events','images','input_tokens','cached_input_tokens',
                         'uncached_input_tokens','output_tokens','reasoning_output_tokens','stage_seconds'):
                vals=sorted(r[name] for r in rows)
                line['mean_'+name]=number(statistics.mean(vals)) if vals else None
                line['median_'+name]=number(statistics.median(vals)) if vals else None
                line['p90_'+name]=number(vals[math.ceil(.9*len(vals))-1]) if vals else None
            tables['stage_summary'].append(line)


def as_csv(rows):
    stream=io.StringIO(newline='')
    if rows:
        w=csv.DictWriter(stream,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return stream.getvalue().encode('utf-8-sig')


def emit():
    state=read(RAW/'status.json')
    tables=gather()
    summarize(tables)
    checkpoint=datetime.now(timezone.utc).isoformat(timespec='seconds')
    ablations=[r for r in tables['episodes'] if r['group']!=BASE]
    flagged=[(r['group'],r['episode'],r['checks']) for r in tables['episodes']
             if r['status']=='scored' and r['checks']!='ok']
    stats=read(RAW/'concurrency.json')
    status=dict(utc=checkpoint,pid=os.getpid(),phase=state.get('phase'),scored=state.get('scored'),
                attempts=dict(Counter(r['status'] for r in ablations)),paired=len(tables['paired']),
                audit_flags=flagged,rows={k:len(v) for k,v in tables.items()},
                codex={k:stats.get(k) for k in ('active','peak','cap','rate_signals')})
    # Readers can always copy a consistent archive while new records arrive.
    tmp=OUT/'efficiency.zip.tmp'
    with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=2) as bundle:
        for name in ('summary','stage_summary','episodes','alarms','stages','model_usage','tools','qwen','paired'):
            data=as_csv(tables[name])
            bundle.writestr(name+'.csv',data)
            path=OUT/(name+'.csv')
            path.with_suffix('.tmp').write_bytes(data)
            path.with_suffix('.tmp').replace(path)
        bundle.write(HERE/'README.md','README.md')
        bundle.writestr('snapshot.json',json.dumps(status,ensure_ascii=False,indent=2))
    tmp.replace(OUT/'efficiency.zip')
    (OUT/'snapshot.tmp').write_text(json.dumps(status,ensure_ascii=False,indent=2)+'\n')
    (OUT/'snapshot.tmp').replace(OUT/'snapshot.json')
    print(checkpoint,status['phase'],status['attempts'],'paired',status['paired'],'flagged',flagged,flush=True)
    return state


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--watch',action='store_true')
    args=parser.parse_args()
    os.umask(0o077)
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/'writer.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        while True:
            try:
                state=emit()
            except Exception:
                if not args.watch:
                    raise
                traceback.print_exc()
            else:
                if not args.watch or state.get('phase') in ('complete','interrupted','cancelled'):
                    break
                if state.get('pid') and not Path('/proc',str(state['pid'])).exists():
                    break
            time.sleep(60)


if __name__=='__main__':
    main()
