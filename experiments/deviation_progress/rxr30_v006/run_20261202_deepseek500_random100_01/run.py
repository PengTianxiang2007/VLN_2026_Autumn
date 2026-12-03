"""Run one independent, chronological DeepSeek review per worker on frozen RxR captures."""
import base64
import collections
import datetime
import fcntl
import hashlib
import json
import multiprocessing as mp
import os
import random
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
BASE=OUT.parent
ONLINE=BASE/'run_20261201_online_qwen400_01'
FROZEN=BASE/'run_20261201_online_qwen50_timing_01'
sys.path.insert(0,str(FROZEN/'source/runtime'))
from core.rxr_node_deviation import uniform_eight
API='https://api.deepseek.com/chat/completions'
MODEL='deepseek-flash'
SEED=20261204
COUNT=100

def read(p):
    return json.loads(p.read_bytes())

def save(p,obj):
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    tmp.replace(p)

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def prepare():
    src=ONLINE/'summary500.json'
    rows=sorted(read(src)['episodes'],key=lambda t:int(t['episode_id']))
    assert len(rows)==len({t['episode_id'] for t in rows})==500
    random.Random(SEED).shuffle(rows)
    frozen=read(HERE.parent/'run_20261201_online_qwen400_01/cohort500.json')['episodes']
    labels={str(t['episode_id']):f'R{i:03}' for i,t in enumerate(frozen,1)}
    caps={}
    for d in [FROZEN,BASE/'run_20261201_online_qwen100_timing_01',ONLINE]:
        for line in (d/'online/result.json').read_text().splitlines():
            x=json.loads(line)
            caps[str(x['episode_id'])]=d/'online'/x['capture']
    tasks=[]
    for r in rows[:COUNT]:
        eid=r['episode_id']; cap=caps[eid]; logger=cap/'qwen_supervision'
        q=read(logger/'result.json')
        nodes=[n for n in q['nodes'] if n!=0]
        assert nodes==sorted(set(nodes)) and (nodes or q['terminal']==0)
        assert not nodes or nodes[-1]==q['terminal']
        scheduled={};a=0
        for b in nodes:
            scheduled[a,b]=list(dict.fromkeys(uniform_eight(a,b)));a=b
        for line in (logger/'events.jsonl').read_text().splitlines():
            v=json.loads(line)
            if v['kind']=='verdict':assert scheduled[v['A'],v['B']]==[i['frame'] for i in v['images']]
        tasks.append(dict(case=labels[eid],episode_id=eid,capture=str(cap.relative_to(ROOT)),nodes=nodes,terminal=q['terminal'],
                          success=r['success'],qwen_first_alarm=q['first_alarm']))
    OUT.mkdir(parents=True,exist_ok=False)
    save(HERE/'sample.json',dict(population=500,seed=SEED,order=f'numeric episode ID then shuffle without replacement, first {COUNT}',tasks=tasks))
    shutil.copyfile(FROZEN/'verdict.txt',OUT/'verdict.txt')
    save(OUT/'protocol.json',dict(created=now(),workers=COUNT,model=MODEL,endpoint=API,temperature=0,max_tokens=512,thinking='disabled',
         seed=SEED,prompt_sha256=digest(OUT/'verdict.txt'),source_sha256=digest(src),sample_sha256=digest(HERE/'sample.json'),runner_sha256=digest(Path(__file__)),
         git_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()))
    save(OUT/'status.json',dict(phase='prepared',tasks=len(tasks)))
    print('prepared',len(tasks),flush=True)

def review_segment(key,prompt,cap,instruction,progress,a,b,folder):
    start=time.monotonic()
    content=[dict(type='text',text=json.dumps(dict(original_instruction=instruction,completed_instruction_at_start=progress),ensure_ascii=False))]
    images=[]
    for i in dict.fromkeys(uniform_eight(a,b)):
        data=(cap/f'{i:04d}.png').read_bytes()
        images.append(dict(frame=i,sha256=hashlib.sha256(data).hexdigest()))
        content.append(dict(type='image_url',image_url=dict(url='data:image/png;base64,'+base64.b64encode(data).decode('ascii'))))
    payload=dict(model=MODEL,temperature=0,max_tokens=512,thinking=dict(type='disabled'),stream=False,
                 messages=[dict(role='system',content=prompt),dict(role='user',content=content)])
    req=urllib.request.Request(API,data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    datafile=folder/f'F{a}_F{b}.jsonl'
    def record(data):
        with datafile.open('a') as f:f.write(json.dumps(data,ensure_ascii=False)+'\n')
    for idx in range(4):
        sent=time.monotonic()
        try:
            with opener.open(req,timeout=300) as response:raw=json.load(response)
        except (OSError,TimeoutError) as ex:
            code=getattr(ex,'code',None)
            message=ex.read(1500).decode(errors='replace') if isinstance(ex,urllib.error.HTTPError) else str(ex)
            record(dict(at=now(),A=a,B=b,images=images,prior=progress,http_status=code,error=message.replace(key,'[redacted]'),elapsed_s=time.monotonic()-sent))
            if idx==3 or (code is not None and code not in (408,429,500,502,503,504)):
                raise RuntimeError(f'API error {code}: '+message.replace(key,'[redacted]')[:350]) from None
            time.sleep(2**(idx+1));continue
        choice=raw['choices'][0]; val=choice['message'].get('content')
        ans=val if isinstance(val,str) else ''
        verdict,sep,prefix=ans.replace('\r\n','\n').partition('\n')
        alarm=ans.strip()=='OFF_ROUTE'
        valid=choice.get('finish_reason')=='stop' and (alarm or verdict=='ON_ROUTE' and (sep or not progress) and instruction.startswith(prefix) and prefix.startswith(progress))
        row=dict(at=now(),A=a,B=b,images=images,prior=progress,raw=raw,valid=bool(valid),api_s=time.monotonic()-sent,wall_s=time.monotonic()-start)
        record(row)
        if valid:return dict(A=a,B=b,deviated=alarm,progress=progress if alarm else prefix,request_id=raw.get('id'),api_s=row['api_s'])
        if idx>=1:raise ValueError('Invalid verdict or nonverbatim prefix; see saved response')
    raise RuntimeError('Retry limit reached')

def worker(task,key):
    case=task['case']; folder=OUT/'cases'/case; folder.mkdir(parents=True,exist_ok=True)
    state=folder/'status.json'
    result=folder/'result.json'
    if result.exists():return
    try:
        cap=ROOT/task['capture']
        instruction=read(cap/'episode.json')['instruction'].strip()
        prompt=(OUT/'verdict.txt').read_text()
        progress='';a=0;calls=[];alarm=None
        for b in task['nodes']:
            save(state,dict(phase='reviewing',pid=os.getpid(),A=a,B=b,at=now(),valid_calls=len(calls)))
            commit=folder/f'valid_F{a}_F{b}.json'
            if commit.exists():r=read(commit)
            else:
                r=review_segment(key,prompt,cap,instruction,progress,a,b,folder);save(commit,r)
            calls.append(r);progress=r['progress']
            if r['deviated']:
                alarm=dict(A=a,B=b);break
            a=b
        save(result,dict(case=case,episode_id=task['episode_id'],first_alarm=alarm,committed_progress=progress,calls=len(calls),completed_at=now()))
        save(state,dict(phase='completed',pid=os.getpid(),calls=len(calls),at=now()))
    except Exception as ex:
        save(state,dict(phase='failed',at=now(),error=str(ex).replace(key,'[redacted]')[:550]))

def summarize(tasks):
    rows=[];failed=[]
    for t in tasks:
        folder=OUT/'cases'/t['case']
        if not (folder/'result.json').is_file():
            failed.append(t['case']);continue
        ds=read(folder/'result.json')
        rows.append(dict(case=t['case'],episode_id=t['episode_id'],success=t['success'],qwen=t['qwen_first_alarm'],deepseek=ds['first_alarm'],calls=ds['calls']))
    groups={}
    for tag in ['qwen','deepseek']:
        groups[tag]={}
        for name,verdict in [('success',1),('failure',0),('unscored',None)]:
            group=[r for r in rows if r['success']==verdict]
            groups[tag][name]=dict(count=len(group),alarms=sum(r[tag] is not None for r in group))
    matrix=collections.Counter(('both' if a and b else 'qwen_only' if a else 'deepseek_only' if b else 'neither') for a,b in ((r['qwen'] is not None,r['deepseek'] is not None) for r in rows))
    stats=dict(completed=len(rows),failed=failed,by_outcome=groups,agreement=dict(matrix),rows=rows)
    save(OUT/'summary.json',stats)
    save(OUT/'status.json',dict(phase='completed' if not failed else 'partial',completed=len(rows),failed=failed,at=now()))
    with (HERE/'README.md').open('a') as f:f.write(f"\n{now()}，有效完成 {len(rows)}/{len(tasks)}，技术未完成 {len(failed)}。逐条结果和配对统计见同名输出目录的 summary.json。\n")

def main():
    tasks=read(HERE/'sample.json')['tasks']
    key=sys.stdin.readline().strip()
    if not key:raise RuntimeError('Missing API credential on stdin')
    ctx=mp.get_context('fork')
    jobs=[ctx.Process(target=worker,args=(t,key),name=t['case']) for t in tasks]
    for j in jobs:j.start()
    save(OUT/'status.json',dict(phase='reviewing',workers={t['case']:j.pid for t,j in zip(tasks,jobs)},at=now()))
    for j in jobs:j.join()
    summarize(tasks)

if __name__=='__main__':
    if '--prepare' in sys.argv:prepare()
    else:
        with (OUT/'queue.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            main()
