"""Evaluate one frozen prompt per round on independent chronological episode chains."""
import collections
import fcntl
import getpass
import json
import multiprocessing
import random
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(ROOT))
from experiments.deviation_progress.rxr30_v006.run_20261202_deepseek500_random100_01 import run as engine

BASE=engine.BASE
OUT=BASE/HERE.name
SEED=20261206

def prepare():
    history=engine.read(BASE/'run_20261201_online_qwen400_01/summary500.json')['episodes']
    eligible=sorted((r for r in history if r['success'] in (0,1)),key=lambda r:int(r['episode_id']))
    assert len(eligible)==len({x['episode_id'] for x in eligible})==486
    chosen=random.Random(SEED).sample(eligible,50)
    cohort=engine.read(HERE.parent/'run_20261201_online_qwen400_01/cohort500.json')['episodes']
    names={str(r['episode_id']):f'R{i:03}' for i,r in enumerate(cohort,1)}
    captures={}
    for name in ['run_20261201_online_qwen50_timing_01','run_20261201_online_qwen100_timing_01','run_20261201_online_qwen400_01']:
        src=BASE/name/'online'
        for l in (src/'result.json').read_text().splitlines():
            x=json.loads(l);captures[str(x['episode_id'])]=src/x['capture']
    rows=[]
    for x in chosen:
        eid=x['episode_id'];cap=captures[eid];q=engine.read(cap/'qwen_supervision/result.json')
        nodes=[n for n in q['nodes'] if n!=0]
        assert nodes==sorted(set(nodes)) and (nodes[-1] if nodes else 0)==q['terminal']
        rows.append(dict(case=names[eid],episode_id=eid,success=x['success'],spl=x['spl'],qwen_first_alarm=q['first_alarm'],capture=str(cap.relative_to(ROOT)),nodes=nodes,terminal=q['terminal']))
    OUT.mkdir(exist_ok=False)
    engine.save(HERE/'sample.json',dict(population=486,seed=SEED,source_count=500,tasks=rows))
    print('eligible, sampled, max segments',len(eligible),len(rows),sum(len(r['nodes']) for r in rows),flush=True)

def report(folder,tasks):
    rows=[]
    for t in tasks:
        d=folder/'cases'/t['case'];s=engine.read(d/'status.json') if (d/'status.json').exists() else {'phase':'worker_error'}
        row=dict(case=t['case'],episode_id=t['episode_id'],success=t['success'],phase=s['phase'],alarm=None)
        if s['phase']=='completed':
            r=engine.read(d/'result.json')
            row.update(alarm=r['first_alarm'],calls=r['calls'])
        else:row['error']=s.get('error',s['phase'])
        rows.append(row)
    groups={}
    for label,succ in [('failure',0),('success',1)]:
        group=[r for r in rows if r['success']==succ]
        complete=[r for r in group if r['phase']=='completed']
        alert=[r for r in complete if r['alarm'] is not None]
        groups[label]=dict(n=len(group),valid=len(complete),alarm=len(alert),unresolved=len(group)-len(complete),first=sum(r['alarm']['A']==0 for r in alert))
    fails=groups['failure'];wins=groups['success']
    detection=fails['alarm']/fails['n']
    upper_fp=(wins['alarm']+wins['unresolved'])/wins['n']
    res=dict(round=folder.name,groups=groups,conservative_detection=detection,conservative_false_alarm=upper_fp,
             floor=detection>=.4 and upper_fp<.2,preferred=detection>=.5 and upper_fp<.15,rows=rows)
    engine.save(folder/'summary.json',res)
    engine.save(folder/'status.json',dict(phase='finished',groups=groups,at=engine.now()))
    print('ROUND RESULT',folder.name,groups,'floor',res['floor'],'preferred',res['preferred'],flush=True)
    return res

def one_round(name,key,tasks):
    if not re.fullmatch(r'r\d\d',name):raise ValueError(name)
    src=HERE/(name+'.txt');assert src.is_file()
    folder=OUT/name;folder.mkdir(exist_ok=False);shutil.copyfile(src,folder/'verdict.txt')
    engine.save(folder/'protocol.json',dict(started=engine.now(),model=engine.MODEL,endpoint=engine.API,workers=50,
        temperature=0,thinking='disabled',max_tokens=512,sampling_seed=SEED,sample_sha256=engine.digest(HERE/'sample.json'),
        prompt_sha256=engine.digest(src),run_sha256=engine.digest(Path(__file__)),engine_sha256=engine.digest(Path(engine.__file__)),
        git_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()))
    engine.OUT=folder
    jobs=[multiprocessing.get_context('fork').Process(target=engine.worker,args=(t,key),name=t['case']) for t in tasks]
    for j in jobs:j.start()
    engine.save(folder/'status.json',dict(phase='running',workers={t['case']:j.pid for t,j in zip(tasks,jobs)},at=engine.now()))
    print('started',name,len(jobs),flush=True)
    for j in jobs:j.join()
    report(folder,tasks)

if __name__=='__main__':
    if '--prepare' in sys.argv:prepare()
    else:
        key=getpass.getpass('Official DeepSeek credential: ')
        if not key:raise SystemExit('No key')
        tasks=engine.read(HERE/'sample.json')['tasks']
        with (OUT/'campaign.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            one_round('r01',key,tasks)
            while True:
                try:name=input('Next round or done: ').strip()
                except EOFError:break
                if name=='done':break
                if name:one_round(name,key,tasks)
