"""Precompute independent front RGB features. No episode labels or poses."""
import os
import time
import argparse
import collections
import concurrent.futures as cf
import cv2
import numpy as np
from sources import DEST, ROOT, fronts, source
cv2.setNumThreads(1)

def sample_frames(a,start,end):
    """Window-local turning boundaries and last forward, known at end."""
    ids={start,end}
    for i in range(start+1,end):
        if (a[i-1]==1)!=(a[i]==1):ids.add(i)
    return sorted(ids)

def read_front(root,t,embed):
    path=root/f'{t:04d}.png'
    pixels=cv2.imread(str(path))
    if pixels is None:raise FileNotFoundError(path)
    gray=cv2.resize(cv2.cvtColor(pixels,cv2.COLOR_BGR2GRAY),(160,120),interpolation=cv2.INTER_AREA)
    view=cv2.cvtColor(cv2.resize(pixels,(384,384),interpolation=cv2.INTER_CUBIC),cv2.COLOR_BGR2RGB) if embed else None
    return gray,view

class Encoder:
    def __init__(self):
        import torch
        from transformers import SiglipVisionModel
        self.torch=torch
        self.model=SiglipVisionModel.from_pretrained(os.environ['VLN_SIGLIP'],local_files_only=True,
                   dtype=torch.bfloat16).eval().to('cuda:0')
        print('loaded',torch.cuda.get_device_name(0),flush=True)

    def __call__(self,views):
        torch=self.torch
        vec=[]
        with torch.inference_mode():
            for i in range(0,len(views),32):
                x=torch.as_tensor(np.stack(views[i:i+32]),device='cuda').permute(0,3,1,2).float()/127.5-1
                pooled=self.model(pixel_values=x.bfloat16()).pooler_output.float()
                vec.append(torch.nn.functional.normalize(pooled,dim=-1).cpu().numpy())
        return np.concatenate(vec)

def jobs(group):
    folder=DEST/'features'/group
    folder.mkdir(parents=True,exist_ok=True)
    for k,c in fronts(group):
        out=folder/(k+'.npz')
        if out.exists():continue
        windows=source(group,k)['windows']
        frames=sorted({t for w in windows for t in sample_frames(c['actions'],w['start'],w['end'])})
        yield out,ROOT/c['capture'],frames

def run(groups):
    encoder=Encoder()
    start=time.monotonic()
    with cf.ThreadPoolExecutor(10) as pool:
        for group in groups:
            queue=collections.deque()
            def save():
                out,indices,futures=queue.popleft()
                loaded=[f.result() for f in futures]
                vectors=encoder([x for _,x in loaded if x is not None])
                with out.with_suffix('.tmp').open('wb') as fp:
                    np.savez(fp,ids=indices,gray=np.stack([y for y,_ in loaded]),features=vectors)
                out.with_suffix('.tmp').replace(out)
            for i,(out,root,indices) in enumerate(jobs(group),1):
                selected=set(indices)
                queue.append((out,indices,[pool.submit(read_front,root,t,t in selected) for t in range(indices[-1]+1)]))
                if len(queue)>=6:save()
                if i==6 or i%25==0:print(group,i,'elapsed',int(time.monotonic()-start),flush=True)
            while queue:save()
            print('complete',group,flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('groups',nargs='+',choices=['open','D','E'])
    run(parser.parse_args().groups)
