"""Frozen successful RxR cohort, shared JEV scores and three offline alarm policies."""
import json
import os
import random
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0,str(ROOT))
from scripts import run_rxr_offline_jev as jev
from scripts.rxr_ablation_reviews import uniform_frames
from experiments.deviation_progress.rxr30_v006.run_20261128_qwen_short1_30_01 import run as q
from core.codex_client import now, sha256
from scripts.run_deviation_progress_review import save, run_case, call_model

OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
ARCH=Path('/mnt/nas/gezuhao/PengTianxiang/VLN-Papers/VLN_2026_Autumn')
jev.SOURCE=ARCH/'outputs/reproduction/streamvln_rxr/run_20261123_01'
jev.SAMPLE=OUT/'selection.json'
CRED=ARCH/'.env.easyjev.local'
read=q.bench.read
DIRECT='根据完整导航指令和按时间排列的近期前视观测，判断截至最后一帧是否已有明确证据表明机器人发生了与指令冲突的通行行为。结合地标、通行方向、空间关系和先后顺序。仅尚未看到下一地标、短暂调整朝向或信息不足均不触发偏航报警。只返回 deviated 布尔值。'
SETTINGS=dict(model='route53-qwen27b',temperature=0,top_p=1,seed=2,max_tokens=8192,chat_template_kwargs={'enable_thinking':False})


def direct(d,nodes,turns,folder):
    sizes={t['node_frame']:len(t['images']) for t in turns}
    for a,b in zip(nodes,nodes[1:]):
        end=b['index']
        count=sizes.get(end,min(7,end-a['index']+1))
        images=[dict(frame=f,role='recent',path=d['image_paths'][d['frames'][f]['image']],image_id=d['frames'][f]['image'])
                for f in range(end-count+1,end+1)]
        request=dict(instruction_en=d['instruction_en'],images=images)
        settings=dict(SETTINGS,response_format=q.response_format('direct',q.object_schema(deviated=dict(type='boolean'))))
        def validate(value,request):
            if not isinstance(value,dict) or set(value)!={'deviated'} or type(value['deviated']) is not bool:
                raise ValueError('Invalid binary answer')
            return value
        _,resp=call_model(request,ROOT,'LOCAL-VLLM-NO-AUTH',DIRECT,settings,folder/b['id'],api_base=q.ENDPOINT,validate_answer=validate)
        if resp['status']!='ok': raise ValueError(resp['error'])
        if resp['answer']['deviated']: return b['emittedAt']
    return None


def episode(eid,candidates,folder):
    if not candidates:return dict(valid=True,nodes=[],full=None,uniform=None,direct=None)
    bench=q.bench
    bench.OUT=folder
    bench.worker(eid,dedup_prompt=q.DEDUP_PROMPT.read_text(),dedup_validator=q.short_relation,
                 dedup_response_format=q.DEDUP_FORMAT,segment_prompt=q.SEGMENT_PROMPT.read_text(),model_call=q.short_call)
    base=folder/eid
    row=q.summarize(base)
    if not row['valid']:raise ValueError('Full review failed validation')
    d=read(OUT/'dataset'/(eid+'.json'))
    turns=read(next((base/'run/cases').glob('*/result.json')))['reviews']
    terminal=d['frames'][-1]['frame']
    frames=[n['frame'] for n in row['retained']]
    def nodes(ticks):return [dict(id=f'S{i:02d}',index=f,emittedAt=f+5) for i,f in enumerate(ticks,1)]
    uniform=uniform_frames(len(frames),terminal)
    d.update(nodes=nodes(uniform),terminal_frame=terminal,image_paths={f['image']:str(jev.SOURCE/f['path']) for f in d['frames']})
    d['final_active_ids']=[n['id'] for n in d['nodes']]
    result=run_case(d,str(base/'uniform'),'LOCAL-VLLM-NO-AUTH',q.SEGMENT_PROMPT.read_text(),SETTINGS,model_call=q.short_call)
    if any(t['status']!='ok' for t in result['reviews']):raise ValueError('Uniform review failed validation')
    last=result['reviews'][-1]
    return dict(valid=True,nodes=frames,uniform_nodes=uniform,full=row['alarm_available_frame'],
        uniform=last['available_at_frame'] if last['answer']['verdict']=='deviated' else None,
        direct=direct(d,nodes(frames),turns,base/'direct'))


def worker():
    jev.run(OUT,24,count=50,group='success',credential_path=CRED,sampler_args=('--version','v002','--mode','active'))
    q.bench.SOURCE=OUT/'manifest.json'
    mapping=read(OUT/'jev/candidates.json')
    save(q.bench.SOURCE,dict(dataset=str(OUT/'dataset'),image_root=str(jev.SOURCE),cases=mapping))
    q.bench.LOCAL=q.ENDPOINT
    os.environ.update(NO_PROXY='*',no_proxy='*')
    rows={}
    for eid,candidates in mapping.items():
        for attempt in (1,2):
            save(OUT/'status.json',dict(phase='qwen',episode=eid,completed=len(rows),attempt=attempt,utc=now()))
            folder=OUT/f'attempt_{attempt}'
            (folder/eid).mkdir(parents=True)
            try:
                row=episode(eid,candidates,folder)
                break
            except Exception as exc:
                row=dict(valid=False,error=repr(exc))
                save(folder/eid/'technical.json',row)
        rows[eid]=row
        save(OUT/'results.json',rows)
    valid=[r for r in rows.values() if r['valid']]
    save(OUT/'status.json',dict(phase='finished',completed=len(rows),valid=len(valid),
         alarms={arm:sum(r[arm] is not None for r in valid) for arm in ('full','uniform','direct')},utc=now()))


if __name__=='__main__':
    if sys.argv[1:]==['worker']:
        try:worker()
        except Exception as exc:
            save(OUT/'status.json',dict(phase='failed',error=str(exc),utc=now()))
            raise
    else:
        jev.credentials(CRED)
        scores=jev.SOURCE/'result.json'
        pool=sorted({str(r['episode_id']) for r in map(json.loads,scores.read_text().splitlines()) if r['success']==1},key=int)
        assert len(pool)==224
        ids=random.Random(2).sample(pool,50)
        OUT.mkdir(parents=True,exist_ok=False)
        save(jev.SAMPLE,dict(episode_ids=ids,seed=2,pool=len(pool),scores_sha256=sha256(scores),direct_prompt=DIRECT,
             git=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
             hashes={str(f):sha256(f) for f in [Path(__file__),Path(q.__file__),Path(jev.__file__),q.SEGMENT_PROMPT,q.DEDUP_PROMPT]}))
        save(OUT/'status.json',dict(phase='jev',completed=0,utc=now()))
        with (OUT/'worker.log').open('x') as log:
            p=subprocess.Popen([sys.executable,'-Bu',__file__,'worker'],cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        save(OUT/'worker.json',dict(pid=p.pid,utc=now()))
        print(p.pid)
