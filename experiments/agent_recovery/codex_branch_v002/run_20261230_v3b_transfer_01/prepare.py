"""Seal MDW OpenNav ASENA and the two paired RxR-F manifests. Never imported by an agent."""
from pathlib import Path
import csv
import gzip
import hashlib
import json
import os
import shutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
E = ROOT/'experiments'
R = E/'deviation_progress/rxr500'
MDW = R/'run_20261229_qwen4_mdw_memory_read_01'
OPEN = E/'agent_recovery/branch_recovery_v003/run_20261229_opennav200_02/asenavln'
PAIRS = R/'run_20261217_memory_04/rxr_pairs.csv'
ORIGIN = HERE.parent/'run_20261229_v3_prompt_01'
ASSETS = Path(os.environ['VLN_RESOURCE_ROOT'])/'assets/StreamVLN'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def data(name):
    with gzip.open(ASSETS/name,'rt') as f:
        episodes=json.load(f)['episodes']
    return {str(x['episode_id']):x for x in episodes}


def write(p,text):
    if p.exists() and p.read_text()!=text:
        raise ValueError('Manifest would change: '+str(p))
    p.write_text(text)


def main():
    config = read(ORIGIN/'b_full/candidate.json')
    assert config['prompt']=='b' and config['tier']=='default'
    assert sha(ORIGIN/'prompts/b.md')==config['prompt_sha256']
    checklist=read(MDW/'split.json')['all']
    with (MDW/'full1/paired.csv').open() as stream:
        labels={r['tag']:r for r in csv.DictReader(stream) if r['variant']=='MDW'}
    assert len(checklist)==len(set(checklist))==len(labels)==500 and set(checklist)==labels.keys()
    with PAIRS.open() as stream:
        pairs={'F_'+r['key']:r for r in csv.DictReader(stream)}
    assert len(pairs)==300 and all(x['group']=='F' for x in pairs.values())
    asena=read(OPEN/'native.json')
    assert sha(ROOT/asena['source'])==asena['source_sha256']
    assert (asena['expert'],asena['seed'],asena['budget'])==('asenavln',100,500)
    op=data('opennav100/rand100.json.gz')
    rxr=data('rxr/val_unseen/val_unseen_guide.json.gz')
    assert read(R/'run_20261217_spatial_02/routes.json')['seed']==100
    ids_rxr=None
    for name,expert,bench,prefix,n in [
            ('asena_open100','asenavln','opennav100','open_asena-',100),
            ('stream_rxr150','streamvln','rxr','F_S',150),
            ('asena_rxr150','asenavln','rxr','F_A',150)]:
        tags=[k for k in checklist if k.startswith(prefix)]
        assert len(tags)==n
        if bench=='opennav100':
            tags=[prefix+i for i in (OPEN/'episodes.txt').read_text().split()]
            assert set(tags)=={k for k in checklist if k.startswith(prefix)}
        scores={}
        for tag in tags:
            if bench=='opennav100':
                eid=tag[len(prefix):]
                ref=asena['episodes'][eid]
                e=op[eid]
            else:
                ref=pairs[tag]
                eid=ref['episode']
                assert ref['expert']==('asena' if expert=='asenavln' else 'streamvln')
                e=rxr[eid]
                assert e['info']['role']=='guide' and e['instruction']['language'] in ('en-IN','en-US')
            h=hashlib.sha256(e['instruction']['instruction_text'].encode()).hexdigest()
            assert ref['scene']==Path(e['scene_id']).stem and ref.get('instruction',h)==h
            assert int(ref['success'])==int(labels[tag]['success']) and abs(float(ref['spl'])-float(labels[tag]['spl']))<1e-6
            scores[eid]=dict(scene=ref['scene'],instruction=h,success=int(ref['success']),spl=float(ref['spl']),mdw_tag=tag)
        assert len(scores)==n
        if bench=='rxr':
            if ids_rxr is not None: assert ids_rxr==list(scores)
            ids_rxr=list(scores)
        else:
            assert set(scores)==set(op)==set(asena['episodes'])
        group=HERE/name
        group.mkdir(exist_ok=True)
        source=OPEN/'native.json' if bench=='opennav100' else PAIRS
        info=dict(benchmark=bench,expert=expert,seed=100,budget=500,source=str(source.relative_to(ROOT)),
                  source_sha256=sha(source),episodes=scores)
        write(group/'episodes.txt',''.join(k+'\n' for k in scores))
        write(group/'native.json',json.dumps(info,indent=1)+'\n')
        write(group/'candidate.json',json.dumps(dict(config,benchmark=bench,expert=expert,n=n,
              reference_sha256=sha(group/'native.json'),ids_sha256=sha(group/'episodes.txt')),indent=2)+'\n')
        print(name,len(scores),sum(x['success'] for x in scores.values()),sum(x['spl']for x in scores.values())/n,list(scores)[:4])
    write(HERE/'b.md',(ORIGIN/'prompts/b.md').read_text())
    old=ROOT/'outputs'/ORIGIN.relative_to(E)/'b_full/launch.json'
    assert sha(old)=='e26534677629bbbfb746a1ff922a883cc3ba92bd35813436bf1ae9bb621391e0'
    write(HERE/'source_b.json',old.read_text())


if __name__=='__main__':
    main()
