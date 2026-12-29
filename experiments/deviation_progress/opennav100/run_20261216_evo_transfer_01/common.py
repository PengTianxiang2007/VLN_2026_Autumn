import sys,json,csv,hashlib
from pathlib import Path
D=Path(__file__).resolve().parent
Z=D.parent/'run_20261216_evo_locked_01'
sys.path.insert(0,str(Z))
from reserve import ROOT,WAVES,PREV,INDEX,RXR,TARS,read,sha,stamp,put_once,OUT as PRIOR
OUT=PRIOR.parent/D.name
REF='run_20261215_moon_mia_01'
TEST=ROOT/'experiments/deviation_progress/rxr500'/REF/'paired.csv'
def rows(p):
    with open(p,encoding='utf-8-sig') as f:
        yield from csv.DictReader(f)
def dev():
    for group in ('A','B','long','rest','C'):
        parent=PRIOR if group=='C' else PREV
        for c in read(parent/(group+'.json')):
            yield c,parent/'v38'/group/(c['key']+'.json')
