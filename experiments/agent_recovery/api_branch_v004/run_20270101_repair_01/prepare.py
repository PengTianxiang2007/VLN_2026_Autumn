"""A new registration, with no dependency on deleted outputs."""
import sys,os,gzip,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
sys.path.insert(0,str(ROOT))
from experiments.agent_recovery.api_branch_v004.run_20261231_open200_r2r600_01 import prepare as old
from scripts.evo_workers import freeze, save, utc, digest
from core.seeding import SEED_SCHEME
read,verify,pin,CAP=old.read,old.verify,old.pin,old.CAP
RX=old.OPEN.parent/'run_20261230_v3b_rxr_de_01'
GROUPS={}
for prefix,e in [('stream','streamvln'),('asena','asenavln')]:
    for name,b,n in [('open100','opennav100',100),('rxr300','rxr',300)]:
        GROUPS[prefix+'_'+name]=(e,b,n)
        if prefix!='asena' or n!=100:
            GROUPS[prefix+'_native_'+name]=(e,b,n)
def native(g):return '_native_' in g
def prepare(freeze_runs=True):
    os.umask(0o077)
    lock=read(old.LOCK)
    verify(digest(old.LOCK)==old.LOCK_SHA256,'lock')
    p=lock['protocol']
    verify((p['seed'],p['supervisor_seed'],p['model'],p['budget'],p['stream_prompt_rng'],p['max_recovery'])==(100,2,'gpt-6.2-sol',500,SEED_SCHEME,CAP),'protocol')
    files=[old.LOCK,old.HERE/'prepare.py',ROOT/'backbone/streamvln/config/vln_rxr.yaml',*HERE.glob('*.py'),HERE/'start.sh']
    for k,v in lock['sha256'].items():
        verify(digest(ROOT/k)==v,k)
        files.append(ROOT/k)
    old.check_resources()
    files+=list(old.configuration()[2])
    verify(digest(HERE/'routes.py')==digest(old.HERE/'routes.py'),'route')
    ids={}
    for b,base,suffix,src in [('opennav100',old.OPEN,'open100',old.resource_root()/'assets/StreamVLN/opennav100/rand100.json.gz'),('rxr',RX,'rxr300',ROOT/'backbone/streamvln/data/datasets/rxr/val_unseen/val_unseen_guide.json.gz')]:
        with gzip.open(src) as f: rows={str(r['episode_id']):r for r in json.load(f)['episodes']}
        order=(base/('asena_'+suffix)/'episodes.txt').read_text().split()
        if b=='opennav100': verify(set(order)==set(rows),b)
        meta={}
        for prefix in ['asena','stream']:
            d=base/(prefix+'_'+suffix)
            ref=read(d/'native.json')
            verify(order==(d/'episodes.txt').read_text().split() and ref['seed']==100 and ref['budget']==500,d)
            for i in order:
                r=rows[i]
                meta[i]=dict(scene=Path(r['scene_id']).stem,instruction=old.signature(r['instruction']['instruction_text']))
                verify(all(ref['episodes'][i][k]==v for k,v in meta[i].items()),i)
            if prefix=='asena' and b=='opennav100':
                pin(HERE/'asena_native_open100.json',(d/'native.json').read_bytes())
        pin(HERE/(b+'.json'),json.dumps(meta,indent=1).encode())
        for g,(expert,bench,n) in GROUPS.items():
            if bench!=b:continue
            verify(len(order)==len(set(order))==n,g)
            ids[g]=order
            (HERE/g).mkdir(exist_ok=True)
            pin(HERE/g/'episodes.txt',(''.join(i+'\n' for i in order)).encode())
    files += [*HERE.glob('*.json'),*HERE.glob('*/episodes.txt')]
    for g,(expert,b,n) in GROUPS.items():
        protocol=dict(p,ids=ids[g],expert=expert,benchmark=b,mode='recovery',controller='api_v3b_v004_'+g,version=lock['version'],rsi=False,route_priority=lock['route_priority'],lock_sha256=old.LOCK_SHA256)
        if native(g):
            protocol.update(mode='native',controller='native_'+b,max_interventions=0,navigation_prompts={},max_recovery=0,threads=[],network='none',supervisor_seed=None,monitor=None,tools=[])
        if freeze_runs:
            for child in ['workers','episodes']:(OUT/g/child).mkdir(parents=True,exist_ok=True)
            freeze(OUT/g,files,protocol)
    return ids
if __name__=='__main__': print({k:len(v) for k,v in prepare(False).items()})
