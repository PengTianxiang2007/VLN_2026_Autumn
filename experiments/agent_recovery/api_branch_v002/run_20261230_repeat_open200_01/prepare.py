"""The frozen API experiment supplies both model settings and matched episode IDs."""
from pathlib import Path
import os,hashlib,json,time
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
PREVIOUS=HERE.parents[1]/'api_branch_v001'
OLD=PREVIOUS/'run_20261230_v3b_rxr_de_01'
PRIOR=PREVIOUS/'run_20261230_v3b_500_01'
ABL=HERE.parents[1]/'codex_branch_v002/run_20261230_v3b_opennav_memory_01'
PREV=ROOT/'outputs'/OLD.relative_to(ROOT/'experiments')
INITIAL=PREV.parent/PRIOR.name
GROUPS={'stream_open100':('streamvln','opennav100',100),'asena_open100':('asenavln','opennav100',100)}
DONORS={'stream_open100':'stream_rxr300','asena_open100':'asena_rxr300'}
CAP=15
CTL=OUT/'handover'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def utc():return time.strftime('%FT%TZ',time.gmtime())
def save(p,data):
    tmp=p.with_name('.'+p.name+'.'+str(os.getpid()))
    tmp.write_text(json.dumps(data,indent=1,ensure_ascii=False)+'\n')
    tmp.replace(p)
def pin(p,data):
    if not p.exists():
        with p.open('xb') as f:f.write(data)
    if p.read_bytes()!=data:raise ValueError('Changed frozen input '+str(p))

def prepare():
    locked=read(PREVIOUS/'locked.json')
    if sha(PREVIOUS/'locked.json')!='35e4e5101021c72bb83cb7ecaf6cc8d2c287161bf1c7e28388573ce099b8794c':
        raise ValueError('Changed provisional V3-B lock')
    for g in GROUPS:
        folder=HERE/g
        folder.mkdir(exist_ok=True)
        for f in ('native.json','episodes.txt','candidate.json'):
            src=PRIOR/g/f
            if sha(src)!=locked['sha256'][str(src.relative_to(ROOT))]:raise ValueError(f)
            pin(folder/f,src.read_bytes())
    for p in [OLD/'b.md',OLD/'routes.py']:
        if sha(p)!=locked['sha256'][str(p.relative_to(ROOT))]:raise ValueError(p)
        pin(HERE/p.name,p.read_bytes())
    print('Original prompts, routes and paired cohorts verified.')

if __name__=='__main__':prepare()
