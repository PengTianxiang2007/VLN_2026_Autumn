"""Replay frozen offline deviation detection on one or more front-RGB recordings.

Each input JSON contains 'capture' (directory of 0000.png, 0001.png, ...),
'instruction', and 'actions'. Use 1 for forward, 2 for left, 3 for right and an
optional final 0 for a proposed STOP. No actions are sent to a simulator.
"""
import argparse
import os
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
EXPERIMENT=ROOT/'experiments/deviation_progress/rxr500'
MAIN=EXPERIMENT/'run_20261217_spatial_02'
LANDMARK=EXPERIMENT/'run_20261217_spatial_03'
TOKEN_REVISION='9fdffc58afc957d1a03a25b10dba0329ab15c2a3'
LIGHTWEIGHT=EXPERIMENT/'run_20261217_spatial_04'
DIFF=EXPERIMENT/'run_20261217_diff_01'
DEFAULT_VERSION='M13-simple'
LITE_VERSIONS=('M12-lite','M13-lite','M14-lite')
STRUCTURED_VERSIONS=('M15','M16','M17','M39','M119','M181','M189','M190','M191','M192')
VERSIONS=(DEFAULT_VERSION,)+STRUCTURED_VERSIONS+('M13-diff',)+LITE_VERSIONS+('M6','M7','M8','M9','M10','M11','M12','M13','M14','M19')


def parse():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('inputs',type=Path,nargs='+')
    p.add_argument('--out',type=Path,help='New directory. With multiple inputs, one subfolder per input stem.')
    p.add_argument('--expert',choices=['streamvln','asena','asenavln'],required=True)
    p.add_argument('--version', choices=VERSIONS, default=DEFAULT_VERSION,
                   help='Frozen detector (default %(default)s). Specify another version to replay a comparison.')
    p.add_argument('--budget',type=int,required=True,help='Original expert action budget, not observed length.')
    p.add_argument('--port',type=int,help='Port of the local Qwen3.8-27B service.')
    p.add_argument('--until-first',action='store_true',help='Exit each replay at its first strict alarm.')
    p.add_argument('--check-inputs',action='store_true',help='Validate frozen settings and recording files only.')
    opt=p.parse_args()
    if opt.expert=='asenavln':opt.expert='asena'
    if opt.budget<1:p.error('budget must be positive')
    if not opt.check_inputs:
        if not opt.out or not opt.port or not 0<opt.port<65536:p.error('an output folder and valid port are required')
        if opt.out.exists():p.error('use an unused output folder')
    if len({s.stem for s in opt.inputs})!=len(opt.inputs):p.error('duplicate recording stems')
    return opt


def main():
    opt=parse()
    if opt.version==DEFAULT_VERSION or opt.version in STRUCTURED_VERSIONS:
        sys.path.insert(0, str(ROOT))
        if opt.version != 'M13-simple':
            from core.evo_recovery.structured_replay import run
        else:
            from core.evo_recovery.simple_replay import run
        return run(opt)

    sys.path[:0]=[str(DIFF),str(LIGHTWEIGHT),str(LANDMARK),str(MAIN),str(ROOT)]
    from context_api import cohort
    from run_recording import recording, evaluate
    from inputs import windows
    import panel
    import supported

    local_only=opt.version in LITE_VERSIONS or opt.version=='M13-diff'
    extra=not local_only and opt.version not in panel.PANEL and opt.version not in supported.PANEL
    if local_only:
        from admission import check as admitted
        if opt.version == 'M13-diff':
            from diff_runner import evaluate as lightweight
            parent = 'M13'
        else:
            from lite import evaluate as lightweight
            parent = opt.version.removesuffix('-lite')
        if parent not in admitted()['admitted']:
            raise ValueError('Version did not pass development checks')
    elif extra:
        from choose import verify,finalists
        from encode import Encoder as TextEncoder
        from run_anchored import evaluate as anchored
        verify()
        if opt.version not in finalists():raise ValueError('Version not admitted to the landmark panel')
    elif opt.version in supported.PANEL:
        from support_report import verify
        from run_supported import evaluate as conservative
        verify()
    else:
        from lock_panel import check
        check()
    samples=[]
    for path in opt.inputs:
        if path.stem in ('','..','.'):raise ValueError('Invalid input name')
        c=recording(path)
        if len(c['actions'])-int(c['actions'][-1]==0)>opt.budget:
            raise ValueError(f'Executed actions exceed the configured budget in {path}')
        if next(iter(windows(c['actions'])),None) is None:
            raise ValueError(f'No complete review window or proposed STOP in {path}')
        samples.append((path.stem,c))
    if opt.check_inputs:
        print(f'Checked {len(samples)} recording(s) and frozen {opt.version} configuration. No model was run.')
        return
    if not local_only:
        from core.paths import resource_root
        from extract import Encoder
        name='siglip-so400m-patch14-384'
        root=resource_root()
        os.environ.setdefault('VLN_SIGLIP',str(root/'models'/name))
        os.environ.setdefault('VLN_SIGLIP_TOKENS',str(root/'cache/huggingface-downloads'/name/TOKEN_REVISION/'spiece.model'))
        visual=Encoder()
        text=TextEncoder() if extra else None
    url=f'http://127.0.0.1:{opt.port}/v1/chat/completions'
    for stem,c in samples:
        out=opt.out if len(samples)==1 else opt.out/stem
        current=SimpleNamespace(**dict(vars(opt),out=out))
        if local_only:lightweight(c,current)
        elif extra:anchored(c,current,visual,text)
        elif opt.version in supported.PANEL:conservative(c,current,visual)
        else:evaluate(c,out,opt.expert,opt.version,opt.budget,url,visual,opt.until_first)
        print(cohort.now(),stem,opt.version,out,flush=True)


if __name__=='__main__':main()
