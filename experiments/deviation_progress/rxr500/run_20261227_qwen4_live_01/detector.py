"""Single-client Qwen4 service. Only a request's selected live RGB frames are read."""
import json
from pathlib import Path
import socket
import sys
from time import perf_counter
import traceback

from common import OUT, ROOT, utc, write, GGUF, VARIANT, MODEL
from contextlib import contextmanager
from replay import Case, parameters
from variant import config
from core.evo_recovery.m192_control import REVIEW, REVIEW_SCHEMA, SELECT, selection_schema

def request(q,allowed_root=OUT):
    folder=Path(q['folder']).resolve()
    if folder.name!='rgb' or allowed_root.resolve() not in folder.parents:
        raise ValueError('Expected the active trace RGB directory')
    kind=q['kind']
    assert kind in ('initial','segment','stage','approach','review','choose')
    frames=q['frames']
    assert frames==sorted(set(frames)) and 1<=len(frames)<=8
    assert all(type(i)==int and 0<=i<=q['end']<=500 for i in frames)
    case=Case(None,{'capture':str(folder)},None)
    case.pending=dict(kind=kind,frames=frames,data=q['data'])
    if kind=='review':
        messages,schema=case.messages(REVIEW),REVIEW_SCHEMA
    elif kind=='choose':
        messages,schema=case.messages(SELECT),selection_schema(q['data']['allowed'])
    else:
        messages,schema=case.request()
    if messages[0]['content']!=q['system'] or schema!=q['schema']:
        raise ValueError('Prompt or schema drift between live and offline adapters')
    return messages,schema

def infer(llm,q,allowed_root):
    from jsonschema import Draft7Validator
    messages,schema=request(q,allowed_root)
    params=parameters(q['kind'],schema)
    start=perf_counter()
    out=llm.chat([messages],sampling_params=[params],use_tqdm=False,
        chat_template_kwargs={'enable_thinking':False,'reasoning_effort':'off'})[0]
    elapsed=perf_counter()-start
    gen=out.outputs[0]
    if q['kind']=='stage':
        assert gen.text in ('A','B','C','D'),gen.text
        answer=gen.text
    else:
        if gen.finish_reason!='stop': raise RuntimeError((gen.finish_reason,gen.text))
        answer=json.loads(gen.text)
        Draft7Validator(schema).validate(answer)
    return dict(answer=answer,raw=gen.text,engine_s=elapsed,
        tokens=len(gen.token_ids),prompt_tokens=len(out.prompt_token_ids))

@contextmanager
def engine(session):
    if VARIANT=='gguf':
        sys.path.insert(0,str(GGUF))
        import llama_backend
        write(session/'engine.json',dict(model=MODEL,options=llama_backend.arguments(1)))
        with llama_backend.serve(session,1) as endpoint:
            def generate(q,root):
                messages,schema=request(q,root)
                return llama_backend.infer(endpoint,q['kind'],messages,schema)
            yield generate
        return
    assert VARIANT=='fp8'
    from vllm import LLM
    cfg=config('fp8')
    write(session/'engine.json',cfg)
    llm=LLM(**cfg)
    try:
        tok=llm.get_tokenizer()
        assert [tok.encode(x,add_special_tokens=False) for x in 'ABCD']==[[32],[33],[34],[35]]
        yield lambda q,root:infer(llm,q,root)
    finally:
        if hasattr(llm,'shutdown'):llm.shutdown()
        elif hasattr(llm.llm_engine,'shutdown'):llm.llm_engine.shutdown()

def serve(session,path):
    with engine(session) as generate:
        with socket.socket(socket.AF_UNIX) as listener:
            listener.bind(path)
            listener.listen(1)
            listener.settimeout(3)
            calls=0
            write(session/'ready.json',dict(utc=utc(),phase='ready',model=MODEL))
            while not (session/'shutdown').exists():
                try: conn,_=listener.accept()
                except socket.timeout: continue
                with conn:
                    conn.settimeout(240)
                    with conn.makefile('rb') as incoming:
                        q=json.loads(incoming.readline(2**21))
                    try: answer=generate(q,Path(path).parent)
                    except Exception:
                        write(session/'failed-request.json',dict(utc=utc(),request=q,error=traceback.format_exc()))
                        raise
                    conn.sendall((json.dumps(answer)+'\n').encode())
                    calls+=1
                    print(utc(),calls,q['kind'],answer['engine_s'],flush=True)
if __name__=='__main__':serve(Path(sys.argv[1]),sys.argv[2])
