"""Offline, causal M192 replays. Only the clock differs between the two arms."""
import base64
import collections
import fcntl
import io
import json
import os
import signal
import sys
import time
import traceback
from pathlib import Path
from unittest.mock import patch

from prepare import HERE, OUT, ROOT, digest, load, fixed10
from core.evo_recovery.m192_memory import new_memory
from core.evo_recovery import simple, structured, route_review_interval as interval, route_review_stop as stop

CLOCKS = dict(adaptive=simple.checkpoints, fixed10=fixed10)
MODEL = ROOT.parents[2]/'resources/models/Qwen4-35B-A3B'
def utc():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())

def save(p, data):
    temp=p.with_name(f'.{p.name}.{os.getpid()}.tmp')
    temp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False)+'\n')
    temp.replace(p)

def inputs():
    meta=load(HERE/'inputs.sha.json')
    assert all(digest(ROOT/k)==h for k,h in meta['files'].items())
    assert digest(OUT/'inputs.json')==meta['inputs']
    return load(OUT/'inputs.json')

def jobs(tasks):
    # Interleave both arms and datasets. Keep each episode's memory separate.
    for i in range(300):
        for j in (i if i<200 else None,i+200):
            if j is None:continue
            c=tasks[j]
            for arm in CLOCKS:
                yield arm,c,OUT/arm/(c['group']+'_'+c['key'])

class Need(Exception):
    def __init__(self,spec): self.spec=spec

class Case:
    def __init__(self,arm,c,folder):
        self.arm,self.c,self.folder=arm,c,folder
        self.pending=None
        self.records=[]
        self.failed=0
        self.lock=None

    def claim(self):
        if (self.folder/'result.json').exists():return False
        self.folder.mkdir(parents=True,exist_ok=True)
        self.lock=(self.folder/'case.lock').open('a')
        try: fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            self.lock.close()
            return False
        if (self.folder/'result.json').exists():
            self.lock.close()
            return False
        for i,p in enumerate(sorted(self.folder.glob('call-*.json'))):
            assert p.name==f'call-{i:04}.json'
            self.records.append(load(p))
        return True

    def advance(self):
        # Reconstruct memory only from this trajectory's own committed Qwen4 calls.
        c=self.c
        index=0
        def ask(kind,frames,data):
            nonlocal index
            spec=dict(kind=kind,frames=frames,data=data)
            if index==len(self.records):
                raise Need(spec)
            rec=self.records[index]
            assert rec['input']==spec,(self.folder,index)
            index+=1
            return dict(frames=frames,data=data,answer=rec['answer'])
        def read(frames,data):
            return ask('initial' if 'words' in data else 'segment',frames,data)['answer']
        def terminal(memory,actions,start,end):
            return interval.finish(memory,actions,start,end,log=io.StringIO(),whole=None,
                stage=lambda f,d: ask('stage',f,d),approach=lambda f,d: ask('approach',f,d))
        m=new_memory(c['instruction'])
        m['capture']=c['capture']
        try:
            # Single-threaded replay. Restore the default before model inference.
            with patch.object(simple,'checkpoints',CLOCKS[self.arm]):
                rows=list(interval.monitor(m,c['actions'],read,terminal,prepare=interval.input_for('M192')))
        except Need as pause:
            self.pending=pause.spec
            return False
        assert index==len(self.records)
        assert [(r['start'],r['end'],r['stop']) for r in rows]==list(CLOCKS[self.arm](c['actions']))
        assert len(rows)==c[self.arm]
        alarm=next((r for r in rows if r['alarm']),None)
        result=dict(arm=self.arm,group=c['group'],key=c['key'],expert=c['expert'],
            sha=c['sha'],version='M192',model=MODEL.name,seed=2,memory=m,first=alarm,
            early=any(r['alarm'] and not r['stop'] for r in rows),calls=index,
            checks=len(rows),finished=utc(),technical_retries=len(list(self.folder.glob('error-*.json'))))
        save(self.folder/'result.json',result)
        self.lock.close()
        return True

    def request(self):
        rec=self.pending
        kind=rec['kind']
        schema=None
        if kind=='initial':system,schema=structured.SYSTEM,structured.SCHEMA
        elif kind=='segment':system,schema=interval.SEGMENT,interval.followup_schema(len(rec['data']['goals']))
        elif kind=='stage':system=interval.STAGE
        else:
            assert kind=='approach'
            system,schema=stop.SYSTEM,stop.SCHEMA
        return self.messages(system),schema

    def messages(self,system):
        rec=self.pending
        text=rec['data'] if isinstance(rec['data'],str) else json.dumps(rec['data'],ensure_ascii=False)
        content=[dict(type='text',text=text)]
        assert 1<=len(rec['frames'])<=8
        for i in rec['frames']:
            image=(ROOT/self.c['capture']/f'{i:04d}.png').read_bytes()
            uri='data:image/png;base64,'+base64.b64encode(image).decode()
            content.extend([dict(type='text',text=f'Frame {i}'),dict(type='image_url',image_url=dict(url=uri))])
        return [dict(role='system',content=system),dict(role='user',content=content)]

    def commit(self,answer,info):
        record=dict(input=self.pending,answer=answer,**info)
        save(self.folder/f'call-{len(self.records):04}.json',record)
        self.records.append(record)
        self.failed=0

def engine_config(tp,seqs):
    return dict(model=str(MODEL),trust_remote_code=True,tokenizer_mode='qwen4',
        dtype='bfloat16',tensor_parallel_size=tp,distributed_executor_backend='mp',
        engram_config=dict(cpu_offload=False,disk_offload=False),cpu_offload_gb=0,
        max_model_len=16384,max_num_seqs=seqs,max_num_batched_tokens=4096,
        gpu_memory_utilization=0.40 if tp==8 else 0.66,
        kv_cache_memory_bytes=(3 if seqs>=8 else 2)*1024**3,
        mm_processor_kwargs={'max_pixels':307200},limit_mm_per_prompt={'image':8,'video':0},
        skip_mm_profiling=True,disable_custom_all_reduce=True,enforce_eager=True,
        enable_flashinfer_autotune=False,seed=2,generation_config='vllm',
        enable_prefix_caching=False,disable_log_stats=True)

def parameters(kind,schema):
    from vllm import SamplingParams
    from vllm.sampling_params import StructuredOutputsParams
    opts=dict(temperature=0,seed=2,max_tokens=512)
    if kind=='stage':
        return SamplingParams(temperature=0,seed=2,max_tokens=1,allowed_token_ids=[32,33,34,35])
    if kind=='segment':
        from xgrammar import Grammar
        g=Grammar.from_json_schema(json.dumps(schema),any_whitespace=False,separators=(', ',': '))
        constraint=StructuredOutputsParams(grammar=str(g))
    else:
        constraint=StructuredOutputsParams(json=schema)
    return SamplingParams(**opts,structured_outputs=constraint)

def execute(llm, tasks, seqs, session):
    from jsonschema import Draft7Validator
    queue=iter(jobs(tasks))
    waiting=collections.defaultdict(collections.deque)
    stats=dict(calls=0,completed=0,errors=0)
    def add(case):
        if case.advance():stats['completed']+=1
        else:waiting[case.pending['kind']].append(case)
    def status(phase,**info):
        rec=dict(utc=utc(),pid=os.getpid(),phase=phase,**stats,**info)
        save(session/'worker.json',rec)
        print(json.dumps(rec),flush=True)
    status('ready')
    exhausted=False
    while True:
        while not exhausted and sum(map(len,waiting.values()))<4*seqs:
            item=next(queue,None)
            if item is None:exhausted=True;break
            case=Case(*item)
            if case.claim():add(case)
        if not any(waiting.values()):break
        kind=max(waiting,key=lambda k:len(waiting[k]))
        pending=waiting[kind]
        size=min(len(pending),seqs if stats['calls'] else 2)
        batch=[pending.popleft() for _ in range(size)]
        messages,schemas=zip(*(c.request() for c in batch))
        params=[parameters(kind,s) for s in schemas]
        names=[c.arm+'/'+c.folder.name for c in batch]
        status('generating',kind=kind,active=names)
        start=time.monotonic()
        results=llm.chat(list(messages),sampling_params=params,use_tqdm=False,
                         chat_template_kwargs={'enable_thinking':False,'reasoning_effort':'off'})
        duration=time.monotonic()-start
        assert len(results)==len(batch)
        for c,res,schema in zip(batch,results,schemas):
            gen=res.outputs[0]
            meta=dict(session=session.name,timestamp=utc(),prompt_tokens=len(res.prompt_token_ids),
                      tokens=len(gen.token_ids),batch_seconds=round(duration,3),batch_size=len(batch),
                      finish=gen.finish_reason)
            try:
                if kind=='stage':
                    if gen.text not in ('A','B','C','D'):raise ValueError(gen.text)
                    answer=gen.text
                else:
                    if gen.finish_reason!='stop':raise ValueError(gen.finish_reason)
                    answer=json.loads(gen.text)
                    Draft7Validator(schema).validate(answer)
            except Exception:
                save(c.folder/f'error-{time.time_ns()}.json',dict(input=c.pending,raw=gen.text,
                       traceback=traceback.format_exc(),**meta))
                stats['errors']+=1
                c.failed+=1
                if c.failed>1:raise
                pending.appendleft(c)
                continue
            c.commit(answer,meta)
            stats['calls']+=1
            add(c)
        status('running',kind=kind,last=names[-1],batch_seconds=round(duration,3))
    status('finished')

def main():
    session=Path(sys.argv[1])
    config=load(session/'launch.json')
    tasks=inputs()
    def end(sig,frame): raise SystemExit(128+sig)
    signal.signal(signal.SIGTERM,end)
    from vllm import LLM
    llm=LLM(**config['engine'])
    try:
        tokenizer=llm.get_tokenizer()
        assert [tokenizer.encode(x,add_special_tokens=False) for x in 'ABCD']==[[32],[33],[34],[35]]
        execute(llm,tasks,config['engine']['max_num_seqs'],session)
    finally:
        if hasattr(llm,'shutdown'):llm.shutdown()
        elif hasattr(llm.llm_engine,'shutdown'):llm.llm_engine.shutdown()

if __name__=='__main__':main()
