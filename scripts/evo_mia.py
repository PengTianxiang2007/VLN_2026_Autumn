"""Serial, local-only service for the published Route2Step MIA. No task labels or policy actions."""
import argparse
import io
import json
import os
from pathlib import Path
import signal
import socket
import sys
import tempfile
import time
import traceback
ROOT=Path(__file__).resolve().parents[1]
ADAPTER=ROOT/'experiments/deviation_progress/opennav100/run_20261215_moon_mia_01'
sys.path[:0]=[str(ROOT),str(ADAPTER)]
from core.evo_recovery.service import reserve,terminate
from scripts.evo_workers import save,utc,digest


def load():
    from replay import Mia,MODELS
    from vllm import LLM,SamplingParams
    # Keep the upstream decoder, prompt, official visual sampler and stop syntax.
    # We serve one request at a time, so there is no need to reserve the batch KV cache.
    m=Mia.__new__(Mia)
    checkpoint=MODELS/'Route2Step/MIA'
    tied=json.loads((checkpoint/'config.json').read_bytes())['text_config']['tie_word_embeddings']
    weights=json.loads((checkpoint/'model.safetensors.index.json').read_bytes())['weight_map']
    assert tied and 'model.embed_tokens.weight' in weights and 'lm_head.weight' not in weights
    m.llm=LLM(model=str(checkpoint),dtype='bfloat16',max_model_len=10240,
        hf_overrides={'tie_word_embeddings':tied,'text_config':{'tie_word_embeddings':tied}},
        limit_mm_per_prompt={'image':16,'video':0},max_num_seqs=1,max_num_batched_tokens=16384,
        enable_prefix_caching=True,kv_cache_memory_bytes=3*1024**3,gpu_memory_utilization=.58,
        skip_mm_profiling=True,enforce_eager=True,cpu_offload_gb=0,seed=100)
    m.tok=m.llm.get_tokenizer()
    m.params=SamplingParams(temperature=0.0,max_tokens=256,seed=100,repetition_penalty=1.05)
    return m


class Frames:
    def __init__(self,directory,t):
        self.directory=Path(directory).resolve(strict=True)
        self.end=t
        assert 0<=t<500 and self.directory.name=='rgb'
        assert self.directory.is_relative_to('/tmp')
        assert self.directory.parts[2].startswith('evo-bridge-')

    def image(self,i):
        from PIL import Image
        assert 0<=i<=self.end
        with Image.open(self.directory/f'{i:04d}.png') as im:
            rgb=im.convert('RGB')
        buf=io.BytesIO()
        rgb.resize((640,480)).save(buf,format='JPEG',quality=95,subsampling=2,optimize=False,progressive=False)
        buf.seek(0)
        return Image.open(buf).convert('RGB')


def evaluate(model,request):
    assert set(request)=={'rgb','t','instruction'}
    t=request['t']
    obs=Frames(request['rgb'],t)
    start=time.perf_counter()
    # The prior adapter's stop_plan is a log field, independent of the MIA prompt.
    # Pass an empty placeholder so no pending or past action can reach the reader.
    try:
        row,=model.infer(obs,[(t,[])],[],request['instruction'],1)
    except ValueError as exc:
        # The upstream parser rejects empty answers before exposing answer_tag.
        if not str(exc).startswith('Empty MIA answer: '):raise
        from mia_eval_m1_static_qa import m1_frame_indices
        ids,_,_=m1_frame_indices(t+1)
        return dict(t=t,frames=[i-1 for i in ids],alarm=False,sub='',valid=False,seconds=time.perf_counter()-start)
    if not row['answer_tag'] or row['finish']!='stop':
        return dict(t=t,frames=row['frames'],alarm=False,sub='',valid=False,seconds=time.perf_counter()-start)
    sub=row['sub_instruction']
    assert len(sub)<=4096
    return dict(t=t,frames=row['frames'],alarm=row['alarm'],sub=sub,valid=True,seconds=time.perf_counter()-start)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('gpu',type=int)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    os.environ['CUDA_VISIBLE_DEVICES']=str(args.gpu)
    assert os.environ['CUDA_DEVICE_ORDER']=='PCI_BUS_ID'
    signal.signal(signal.SIGTERM,terminate)
    status=out/'status.json'
    meta=dict(gpu=args.gpu,pid=os.getpid(),started=utc(),script=digest(Path(__file__)),seed=100,
              kv_bytes=3*1024**3,model='Route2Step/MIA',replay=digest(ADAPTER/'replay.py'))
    save(status,dict(meta,phase='loading'))
    total=0
    try:
        with reserve(args.gpu,26000),tempfile.TemporaryDirectory(prefix='evo-mia-',dir='/tmp') as td:
            model=load()
            with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as serve:
                socket_path=str(Path(td)/'reader.sock')
                serve.bind(socket_path)
                serve.listen(12)
                serve.settimeout(1.)
                meta.update(ready=utc(),socket=socket_path)
                save(status,dict(meta,phase='ready'))
                while not (out/'release').exists():
                    if time.gmtime()[:5]>=(2026,12,27,16,35):raise TimeoutError('Job deadline')
                    try:sock,_=serve.accept()
                    except socket.timeout:continue
                    with sock:
                        sock.settimeout(60)
                        with sock.makefile('rb') as incoming:
                            request=json.loads(incoming.readline(65536))
                        try:answer=evaluate(model,request)
                        except Exception as exc:
                            traceback.print_exc()
                            answer={'error':type(exc).__name__}
                        try:sock.sendall(json.dumps(answer,ensure_ascii=False).encode()+b'\n')
                        except BrokenPipeError:print('Reader disconnected',flush=True)
                        total+=1
                        if total%50==0:print('SERVED',utc(),total,flush=True)
    except BaseException as exc:
        save(status,dict(meta,phase='interrupted',ended=utc(),error=type(exc).__name__,requests=total))
        raise
    else:save(status,dict(meta,phase='released',ended=utc(),requests=total))


if __name__=='__main__':main()
