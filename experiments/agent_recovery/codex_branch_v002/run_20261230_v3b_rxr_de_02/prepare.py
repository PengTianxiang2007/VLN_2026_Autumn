"""Reconcile the original, paired RxR D/E manifests against the English guide archive."""
import csv
import gzip
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PRIOR = HERE.parent/'run_20261230_v3b_transfer_01'
RXR = ROOT/'experiments/deviation_progress/rxr500'
CASES = RXR/'run_20261218_m192_de_01/M192_DE_cases.csv'
GUIDE = Path(os.environ['VLN_RESOURCE_ROOT'])/'assets/StreamVLN/rxr/val_unseen/val_unseen_guide.json.gz'


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rows(p):
    with p.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def write(p, text):
    if p.exists():
        if p.read_text()!=text:
            raise ValueError('Registered input mismatch '+str(p))
    else:
        p.write_text(text)


def main():
    for name in ('b.md','source_b.json'):
        write(HERE/name,(PRIOR/name).read_text())
    with gzip.open(GUIDE,'rt') as f:
        data={str(r['episode_id']):r for r in json.load(f)['episodes']
              if r['instruction']['language'] in ('en-IN','en-US') and r['info']['role']=='guide'}
    selected=rows(CASES)
    assert len(selected)==600
    reference={}
    for group in ('D','E'):
        source=RXR/'run_20261217_spatial_02'/f'cases_{group}.csv'
        for r in rows(source):
            if r['version']=='v106':
                assert r['seed']=='100' and r['group']==group
                reference[group,r['expert'],r['episode']]=r
    assert len(reference)==600
    f_ids=set((PRIOR/'stream_rxr150/episodes.txt').read_text().split())
    assert len(f_ids)==150 and set((PRIOR/'asena_rxr150/episodes.txt').read_text().split())==f_ids
    order=None
    for group,expert,key in [('stream_rxr300','streamvln','streamvln'),('asena_rxr300','asenavln','asena')]:
        scores={}
        for r in selected:
            if r['expert']!=key:
                continue
            eid,g=r['episode'],r['group']
            native=reference[g,key,eid]
            ep=data[eid]
            assert eid not in f_ids and eid not in scores
            assert native['scene']==r['scene']==Path(ep['scene_id']).stem
            assert native['key']==r['key'] and r['language']==ep['instruction']['language']
            assert native['success']==r['success'] and abs(float(native['spl'])-float(r['spl']))<1e-6
            h=hashlib.sha256(ep['instruction']['instruction_text'].encode()).hexdigest()
            scores[eid]=dict(scene=r['scene'],instruction=h,success=int(native['success']),
                             spl=float(native['spl']),subset=g,source_key=r['key'])
        assert len(scores)==len(set(v['instruction'] for v in scores.values()))==300
        assert Counter(v['subset'] for v in scores.values())=={'D':150,'E':150}
        assert not set(v['instruction']for v in scores.values())&{
            hashlib.sha256(data[e]['instruction']['instruction_text'].encode()).hexdigest() for e in f_ids}
        if order is not None:
            assert order==list(scores)
        order=list(scores)
        out=HERE/group
        out.mkdir(exist_ok=True)
        source=dict(expert=expert,benchmark='rxr',seed=100,budget=500,
                    source=str(CASES.relative_to(ROOT)),source_sha256=digest(CASES),episodes=scores)
        write(out/'episodes.txt',''.join(i+'\n' for i in order))
        write(out/'native.json',json.dumps(source,indent=1)+'\n')
        config=dict(prompt='b',prompt_sha256=digest(HERE/'b.md'),tier='default',pairs=4,
                    benchmark='rxr',expert=expert,n=300,
                    reference_sha256=digest(out/'native.json'),ids_sha256=digest(out/'episodes.txt'))
        write(out/'candidate.json',json.dumps(config,indent=2)+'\n')
        print(group,len(scores),sum(v['success'] for v in scores.values()),
              round(sum(v['spl'] for v in scores.values())/len(scores),6),order[:4])
    write(HERE/'cohort.csv','episode,subset,seed\n'+''.join(
        f"{k},{v['subset']},100\n" for k,v in scores.items()))


if __name__=='__main__':
    main()
