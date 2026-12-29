"""Check the public handback API against the recorded training decisions and frozen test choices."""
from pathlib import Path
import json
import sys
BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[3]
EXP=BASE.parent
Y=ROOT/'outputs'/EXP.relative_to(ROOT/'experiments')
TRAIN=Y/'run_20261226_42_interface_train'
TEST=Y/'run_20261226_43_interface_eval'
LATER=Y/'run_20261227_52_external'
sys.path.insert(0,str(ROOT))
from core.evo_handback import load_state,decide,next_block
from core.evo_handback_training import training_block


def read(p):
    return json.loads(p.read_bytes())


def confirmed(q,slot,bank):
    decision=decide(bank,**slot)
    assert (decision.arm,decision.sector,decision.angle)==(q['chosen'],q['sector'],q['angle'])
    return decision


def make(r,state):
    x=r['side']
    assert state in ('aligned','side') and x in (2,3)
    tail=[x]*3+[x if state=='side' else 5-x]*3
    control=''.join('SFLR'[a] for a in r['actions'][r['t']:]+tail)
    return dict(frame=r['h']+6,correction=control,cutoff=r['h'])


def training():
    bank=load_state('zero')
    data={r['eid']:r for r in read(TRAIN/'positions.json')}
    visited=set()
    for i in range(4):
        ledger=read(TRAIN/f'choices-{i}.json')
        assert bank==ledger['policy']==read(TRAIN/f'G{i}.json')
        block=[]
        choose=training_block(bank,i)
        for q in ledger['labels']:
            e=q['eid']
            assert e not in visited
            visited.add(e)
            d=choose(**make(data[e],q['state']))
            assert (d.arm,d.sector,d.angle)==(q['arm'],q['sector'],q['angle'])
            f=TRAIN/f'block{i}'/('episode-'+e)
            p=read(f/'feedback.json')
            assert list(d.feedback(p[2]))==p
            block.append((d,p[2]))
        bank=next_block(bank,block)
        assert bank==read(TRAIN/f'G{i+1}.json')
    assert visited==data.keys() and bank==load_state()
    print('Training choices and G0–G4',len(visited))
    return bank


def verify_examples(bank,folder,labels):
    data={r['eid']:r for r in read(folder/'positions.json')}
    n=0
    for q in labels:
        decision=confirmed(q,make(data[q['eid']],q['state']),bank)
        f=folder/'episodes'/('episode-'+q['eid'])/(q['state']+'_'+q['chosen']+'.json')
        z=read(f)
        assert z['handback']==decision.frame and z['moves']==len(z['correction'])
        if decision.slots:assert list(decision.slots)==z['slots']
        n+=1
    assert n==len(data)*2
    print('Frozen choices',folder.name,n)


def main():
    assert (EXP/TRAIN.name/'summary.json').is_file() and (EXP/TEST.name/'summary.json').is_file()
    bank=training()
    rules=read(TEST/'choices.json')
    verify_examples(bank,TEST,rules['committed'])
    source={r['eid']:r for r in read(Y/'run_20261226_40_alignment/cases.json')}
    for q in rules['secondary']:
        m=source[q['eid']]
        path=m[q['state']]
        confirmed(q,dict(frame=m['t']+len(path),correction=path,cutoff=m['b']),bank)
    print('Natural assignments',len(rules['secondary']))
    if '--held' in sys.argv:
        assert (EXP/LATER.name/'summary.json').exists()
        for stage in ('r2r','rxr'):
            p=LATER/stage
            verify_examples(bank,p,read(p/'choices.json'))


if __name__=='__main__':main()
