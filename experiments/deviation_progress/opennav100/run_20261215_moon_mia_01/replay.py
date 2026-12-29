"""Offline decision-point replay. Model inputs are explicitly limited to causal observations."""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import sys
import time
import zipfile
from functools import lru_cache
from datetime import datetime, timezone
from prepare import ROOT, HERE, OUT

RESOURCE=Path(os.environ['VLN_RESOURCE_ROOT'])
SOFTWARE=RESOURCE/'software/opennav-judges'
MODELS=RESOURCE/'models'
sys.path.insert(0,str(SOFTWARE))

def now():
    return datetime.now(timezone.utc).isoformat()

def save(path,obj):
    temp=path.with_suffix(f'.{os.getpid()}.tmp')
    temp.write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False)+'\n')
    temp.replace(path)

def batches(rows,size):
    for i in range(0,len(rows),size):
        yield rows[i:i+size]

class Frames:
    """Read only the sampled RGB frames. The optional archive contains unchanged PNGs."""
    def __init__(self,case,model):
        self.source=ROOT/case['capture']
        self.model=model
        path=RESOURCE/'cache/opennav-judges/rgb'/(case['key']+'.zip')
        self.archive=zipfile.ZipFile(path) if path.exists() else None
        self.image=lru_cache(maxsize=128)(self.load)

    def load(self,i):
        from PIL import Image
        name=f'{i:04d}.png'
        src=io.BytesIO(self.archive.read(name)) if self.archive else self.source/name
        with Image.open(src) as img:
            rgb=img.convert('RGB')
        if self.model=='moon':
            from moon import navida_io
            return navida_io.resize_navida(navida_io.jpeg_roundtrip(rgb))
        # Route2Step Habitat evaluator default vLLM serialization.
        buf=io.BytesIO()
        rgb.resize((640,480)).save(buf,format='JPEG',quality=95,subsampling=2,
                                  optimize=False,progressive=False)
        buf.seek(0)
        return Image.open(buf).convert('RGB')

    def close(self):
        self.image.cache_clear()
        if self.archive:self.archive.close()

class Moon:
    def __init__(self):
        import torch,transformers
        from transformers import AutoProcessor,AutoImageProcessor,Qwen3VLForConditionalGeneration,Qwen3VLConfig
        from peft import PeftModel
        from moon import navida_io
        from moon.harness.judge import LABELS
        from moon.monitor.score import calibrated_tau
        navida_io.configure('qwen3_vl')
        base=MODELS/'MOON/base_policy/navida_qwen3vl_stage2_v2'
        adapter=MODELS/'MOON/judge_checkpoint-1500'
        self.tau=calibrated_tau('r2r')
        cfg=json.loads((base/'config.json').read_text())
        compat={}
        if transformers.__version__.startswith('4.'):
            # The checkpoint was exported by Transformers 5.15.
            rope=cfg['text_config'].pop('rope_parameters')
            cfg['text_config']['rope_theta']=rope.pop('rope_theta')
            cfg['text_config']['rope_scaling']=rope
            compat['extra_special_tokens']={}
        model=Qwen3VLForConditionalGeneration.from_pretrained(
            str(base),config=Qwen3VLConfig.from_dict(cfg),torch_dtype=torch.bfloat16,
            attn_implementation='sdpa',local_files_only=True)
        self.model=PeftModel.from_pretrained(model,str(adapter),adapter_name='judge',local_files_only=True)
        self.model.to('cuda:0').eval()
        layers=[m for m in self.model.modules() if 'judge' in getattr(m,'lora_A',{})]
        assert len(layers)==144 and all(m.lora_A['judge'].weight.shape[0]==32 for m in layers)
        assert all(p.is_cuda for p in self.model.parameters())
        self.proc=AutoProcessor.from_pretrained(str(base),local_files_only=True,**compat)
        self.proc.image_processor=AutoImageProcessor.from_pretrained(str(base),use_fast=False,local_files_only=True)
        tok=self.proc.tokenizer
        tok.padding_side='left'
        self.ids=[tok.encode(x,add_special_tokens=False) for x in LABELS]
        assert all(len(v)==1 for v in self.ids) and tok.encode('stop',add_special_tokens=False)==[9495]
        self.ids=[x[0] for x in self.ids]
        print('Judge loaded',self.ids,'LoRA',len(layers),'processor',type(self.proc.image_processor),flush=True)

    def infer(self,obs,plans,actions,instruction,bs):
        import torch
        from moon.harness.history import sample_history_indices
        from moon.harness.chunking import ACTION_NAMES
        from moon.harness.judge import LABELS,build_judge_prompt,judge_messages
        from moon.monitor.score import lost_margin,RollingRisk
        rolling=RollingRisk(window=3)
        records=[]
        eligible=[(t,a) for t,a in plans if 0 not in a]
        for group in batches(eligible,bs):
            images,texts,indices=[],[],[]
            for t,proposal in group:
                idx=sample_history_indices(t)
                frames=[obs.image(i) for i in idx]
                msg=build_judge_prompt(len(idx),instruction,[ACTION_NAMES[a] for a in actions[max(0,t-12):t]],
                                       [ACTION_NAMES[a] for a in proposal])
                texts.append(self.proc.apply_chat_template(judge_messages(msg,frames),
                                                          tokenize=False,add_generation_prompt=True))
                images.append(frames)
                indices.append(idx)
            data=self.proc(text=texts,images=images,return_tensors='pt',padding=True).to('cuda:0')
            with torch.inference_mode():
                logits=self.model(**data,use_cache=False,logits_to_keep=1).logits[:,-1,self.ids].float()
                probs=logits.softmax(-1).tolist()
            for (t,proposal),idx,p in zip(group,indices,probs):
                label=dict(zip(LABELS,p))
                score=lost_margin(label)
                risk=rolling.update(score)
                assert math.isfinite(risk)
                records.append(dict(t=t,frames=idx,proposed=proposal,probs=label,score=score,
                                    risk=risk,alarm=bool(risk>self.tau)))
        return records

def mia_parse(text):
    answer=re.search(r'<answer>(.*?)</answer>',text,re.S|re.I)
    if answer:
        sub=answer.group(1).strip()
    else:
        sub=re.sub(r'<think>.*?</think>','',text,flags=re.S|re.I).strip()
        sub=re.sub(r'^(Analyze|Reasoning|Instruction|Next Instruction to Execute):\s*','',sub,flags=re.I)
    if not sub:raise ValueError('Empty MIA answer: '+repr(text[:180]))
    return sub, bool(re.match(r'^\s*(?:Recovering|Recovring)\s*[:：]',sub,re.I)), bool(answer)

class Mia:
    def __init__(self):
        from vllm import LLM,SamplingParams
        model=MODELS/'Route2Step/MIA'
        # Transformers 5 defaults the outer Qwen2.5-VL config to untied. This
        # 4.57 export sets tying on the text config and only stores embed_tokens.
        tied=json.loads((model/'config.json').read_bytes())['text_config']['tie_word_embeddings']
        weights=json.loads((model/'model.safetensors.index.json').read_bytes())['weight_map']
        assert tied and 'model.embed_tokens.weight' in weights and 'lm_head.weight' not in weights
        self.llm=LLM(model=str(model),dtype='bfloat16',max_model_len=10240,
                     hf_overrides={'tie_word_embeddings':tied,'text_config':{'tie_word_embeddings':tied}},
                     limit_mm_per_prompt={'image':16,'video':0},max_num_seqs=24,
                     max_num_batched_tokens=16384,enable_prefix_caching=True,
                     kv_cache_memory_bytes=10*1024**3,skip_mm_profiling=True,
                     enforce_eager=True,seed=100)
        self.tok=self.llm.get_tokenizer()
        self.params=SamplingParams(temperature=0.0,max_tokens=256,seed=100,repetition_penalty=1.05)

    def infer(self,obs,plans,actions,instruction,bs):
        from mia_eval_m1_static_qa import m1_frame_indices,m1_prompt
        records=[]
        for group in batches(plans,bs):
            inputs,indices=[],[]
            for t,_ in group:
                ids,h,c=m1_frame_indices(t+1)
                idx=[i-1 for i in ids]
                assert idx[-1]==t and min(idx)>=0
                frames=[obs.image(i) for i in idx]
                question=m1_prompt(instruction,h,c).replace('<image>','').strip()
                messages=[dict(role='system',content='You are an intelligent navigation robot.'),
                          dict(role='user',content=[dict(type='image') for _ in idx]+[dict(type='text',text=question)])]
                prompt=self.tok.apply_chat_template(messages,tokenize=False,add_generation_prompt=True)
                inputs.append(dict(prompt=prompt,multi_modal_data={'image':frames}))
                indices.append(idx)
            results=self.llm.generate(inputs,self.params,use_tqdm=False)
            assert len(results)==len(group)
            for (t,proposal),idx,result in zip(group,indices,results):
                gen=result.outputs[0]
                sub,alarm,tag=mia_parse(gen.text)
                records.append(dict(t=t,frames=idx,stop_plan=0 in proposal,response=gen.text,
                                    sub_instruction=sub,alarm=alarm,answer_tag=tag,finish=gen.finish_reason))
        return records

def run(args):
    name=args.model
    data=(OUT/'cases.json').read_bytes()
    digest=hashlib.sha256(data).hexdigest()
    cases=json.loads(data)
    directory=OUT/name
    directory.mkdir(parents=True,exist_ok=True)
    queue=[r for r in cases if not (directory/(r['key']+'.json')).exists()]
    if not queue:return
    print(now(),'loading',name,len(queue),flush=True)
    judge=Moon() if name=='moon' else Mia()
    import torch
    print(now(),'ready',name,flush=True)
    # Stable order by ID. Nonblocking per-case locks let late workers join safely.
    import fcntl
    count=0
    for r in queue:
        path=directory/(r['key']+'.json')
        if path.exists():continue
        with open(directory/(r['key']+'.lock'),'a') as f:
            try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:continue
            if path.exists():continue
            start=time.monotonic()
            obs=Frames(r,name)
            try:
                rows=judge.infer(obs,r['plans'],r['actions'],r['instruction'],args.batch)
            finally:
                obs.close()
            expected=[t for t,a in r['plans'] if name=='mia' or 0 not in a]
            assert [v['t'] for v in rows]==expected
            assert all(v['frames'][-1]==v['t'] and max(v['frames'])<=v['t'] for v in rows)
            alarm=next((v['t'] for v in rows if v['alarm']),None)
            elapsed=time.monotonic()-start
            save(path,dict(key=r['key'],input_sha256=digest,model=name,device=os.environ.get('CUDA_VISIBLE_DEVICES'),
                           time=now(),elapsed=elapsed,first=alarm,records=rows))
            print(now(),r['key'],len(rows),'first',alarm,round(elapsed,2),flush=True)
            count+=1
            if args.limit and count>=args.limit:break
    print(now(),'finished',count,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',choices=['moon','mia'])
    p.add_argument('--batch',type=int)
    p.add_argument('--limit',type=int,default=0)
    args=p.parse_args()
    args.batch=args.batch or (4 if args.model=='moon' else 32)
    run(args)
