"""Small local pipe for the already-installed, frozen MOON judge. No HTTP or external service."""
from contextlib import redirect_stdout
import json
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ADAPTER=HERE.parent/'experiments/deviation_progress/opennav100/run_20261215_moon_mia_01'


def main(out):
    sys.path.insert(0,str(ADAPTER))
    from replay import Moon
    import torch
    from PIL import Image
    from moon import navida_io
    model=Moon()
    model.model.requires_grad_(False)
    assert model.tau==2.54 and not model.model.training
    assert {str(p.device) for p in model.model.parameters()}=={'cuda:0'}
    def send(info):
        out.write(json.dumps(info,allow_nan=False)+'\n')
        out.flush()
    send(dict(tau=model.tau,uuid=os.environ['CUDA_VISIBLE_DEVICES'],pid=os.getpid(),
              parameters=sum(p.numel() for p in model.model.parameters())))

    class Observations:
        def __init__(self,folder,end):
            self.folder,self.end=Path(folder),end

        def image(self,i):
            assert 0<=i<=self.end
            with Image.open(self.folder/f'{i:04d}.png') as im:
                return navida_io.resize_navida(navida_io.jpeg_roundtrip(im.convert('RGB')))

    for line in sys.stdin:
        req=json.loads(line)
        t=len(req['actions'])
        assert 0<=t<500 and req['plan'] and 0 not in req['plan'] and 0 not in req['actions']
        obs=Observations(req['rgb'],t)
        row,=model.infer(obs,[(t,req['plan'])],req['actions'],req['instruction'],1)
        assert max(row['frames'])==t
        # Each inference returns a raw margin. Each episode owns its own rolling score.
        send(dict(frames=row['frames'],score=row['score'],peak_mib=round(torch.cuda.max_memory_allocated()/2**20)))


if __name__=='__main__':
    channel=sys.stdout
    with redirect_stdout(sys.stderr):main(channel)
