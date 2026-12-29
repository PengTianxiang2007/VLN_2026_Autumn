"""Encode independent requested texts with the text tower of the existing SigLIP."""
import json,os,sys,time,hashlib
from pathlib import Path
import numpy as np
from bridge import HERE,OUT,ROOT,cohort,sources,descriptions,prompts

TOKENIZER_SHA='1e5036bed065526c3c212dfbe288752391797c4bb1a284aa18c9a0b23fcaf8ec'


class Encoder:
    def __init__(self):
        import torch
        from safetensors import safe_open
        from transformers import SiglipTextModel
        import sentencepiece as sp
        self.torch=torch
        p=Path(os.environ['VLN_SIGLIP_TOKENS'])
        if cohort.sha(p)!=TOKENIZER_SHA:raise ValueError('unexpected vocabulary')
        self.tokenizer=sp.SentencePieceProcessor(model_file=str(p))
        assert self.tokenizer.eos_id()==1 and self.tokenizer.vocab_size()==32000
        path=Path(os.environ['VLN_SIGLIP'])
        self.model=SiglipTextModel.from_pretrained(path,local_files_only=True,
                                dtype=torch.bfloat16).eval().to('cuda:0')
        assert self.model.config.max_position_embeddings==64
        with safe_open(path/'model.safetensors',framework='np') as f:
            self.scale=float(np.exp(f.get_tensor('logit_scale')[0]))
            self.bias=float(f.get_tensor('logit_bias')[0])

    def __call__(self,labels):
        # SigLIP pools the last (padded) token. EOS is the model's pad token.
        torch=self.torch
        templates=[z for label in labels for z in descriptions(label)]
        enc=[self.tokenizer.encode(z.lower())[:63] for z in templates]
        if not enc:return np.empty((0,len(descriptions('')),1152),dtype='float32')
        IDs=[tokens+[1]*(64-len(tokens)) for tokens in enc]
        chunks=[]
        with torch.inference_mode():
            for i in range(0,len(IDs),64):
                idx=torch.as_tensor(IDs[i:i+64],device='cuda')
                pool=self.model(input_ids=idx).pooler_output.float()
                chunks.append(torch.nn.functional.normalize(pool,dim=-1).cpu().numpy())
        feat=np.concatenate(chunks).reshape(len(labels),-1,1152)
        assert np.isfinite(feat).all()
        return feat


def entries(group):
    if group=='F':
        seal=cohort.read(cohort.HERE/'paired_sealed.json')
        assert len(seal['front'])==300
        for k,h in seal['front'].items():
            p=cohort.OUT/'rgb'/(k+'.json')
            assert cohort.sha(p)==h
            yield k,cohort.read(p)['instruction']
    else:
        for k,c in sources.fronts(group):yield k,c['instruction']


def encode(group,model):
    dest=OUT/'text'/group
    dest.mkdir(parents=True,exist_ok=True)
    # Deduplicate exact strings solely as a compute optimisation. The model
    # processes each string independently with fixed padding, no label inputs.
    jobs={k:prompts(text) for k,text in entries(group) if not (dest/(k+'.npz')).exists()}
    labels=list(dict.fromkeys(s for items in jobs.values() for s in items))
    start=time.monotonic()
    vectors=model(labels)
    lookup={k:i for i,k in enumerate(labels)}
    for k,names in jobs.items():
        subset=vectors[[lookup[name] for name in names]]
        with (dest/(k+'.tmp')).open('wb') as file:
            np.savez(file,labels=np.asarray(names,dtype='U'),vectors=subset,
                     scale=model.scale,bias=model.bias)
        (dest/(k+'.tmp')).rename(dest/(k+'.npz'))
    print(cohort.now(),group,'trajectories',len(jobs),'phrases',len(labels),'seconds',
          round(time.monotonic()-start,3),flush=True)


if __name__=='__main__':
    groups=sys.argv[1:]
    if not groups or not set(groups)<=set(('open','D','E','F')):raise ValueError('Invalid group')
    if groups!=['open']:
        from choose import verify
        verify()
    model=Encoder()
    for group in groups:encode(group,model)
