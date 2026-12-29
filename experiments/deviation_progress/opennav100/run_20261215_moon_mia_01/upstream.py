"""Fetch only the original prompt, preprocessing and scoring code. Pin by content."""
from pathlib import Path
import os, hashlib, subprocess
from concurrent.futures import ThreadPoolExecutor
from prepare import HERE

directory=Path(os.environ['VLN_RESOURCE_ROOT'])/'software/opennav-judges'
paths={'mia_agent_dual_qwen2_5_lm.py':'agent_dual_qwen2_5_lm.py',
       'mia_eval_m1_static_qa.py':'eval_m1_static_qa.py',
       'mia_habitat_eval.py':'habitat_vln/habitat_eval_qwen2_5_dual_lm.py',
       'moon_navida_io.py':'moon/navida_io.py','moon_score.py':'moon/monitor/score.py'}
for module in ('judge','host','loop','history','settings','chunking'):
    paths['moon_'+module+'.py']='moon/harness/'+module+'.py'

def obtain(line):
    digest,name=line.split()
    target=directory/name
    src=paths[name]
    moon=name.startswith('moon_')
    org='AutoLab-SAI-SJTU/MOON' if moon else 'BUAA-GAMMA-LAB/Route2Step'
    if target.exists():
        data=target.read_bytes()
    else:
        data=subprocess.check_output(['curl','-q','-fsSL','--retry','3','--max-time','60',
                                      f'https://raw.githubusercontent.com/{org}/main/{src}'])
    if hashlib.sha256(data).hexdigest()!=digest:raise ValueError('Source hash mismatch: '+name)
    if not target.exists():target.write_bytes(data)
    if moon:
        alias=directory/src
        alias.parent.mkdir(parents=True,exist_ok=True)
        if not alias.exists():alias.symlink_to(os.path.relpath(target,alias.parent))
        assert alias.resolve()==target.resolve()

if __name__=='__main__':
    directory.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(obtain,(HERE/'upstream.sha256').read_text().splitlines()))
    print('Verified sources:',directory)
