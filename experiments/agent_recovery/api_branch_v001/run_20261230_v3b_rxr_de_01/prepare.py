"""Reuse the frozen RxR D/E English guide cohorts, with no Codex decisions."""
import csv
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PREVIOUS = HERE.parent / 'run_20261230_v3b_500_01'
CATALOG = HERE.parent.parent / 'codex_branch_v002' / 'run_20261230_v3b_rxr_de_02'
ABL = CATALOG.parent / 'run_20261230_v3b_opennav_memory_01'
OUT = ROOT / 'outputs' / HERE.relative_to(ROOT / 'experiments')
PREV = OUT.parent / PREVIOUS.name
GROUPS = {'stream_rxr300': ('streamvln', 'rxr', 300), 'asena_rxr300': ('asenavln', 'rxr', 300)}
PRIOR = {'stream_open100': 100, 'asena_open100': 100, 'stream_rxr150': 150, 'asena_rxr150': 150}
CAP = 15


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def pin(p, raw):
    if p.exists():
        if p.read_bytes() != raw:
            raise ValueError(f'Changed frozen input {p}')
    else:
        p.write_bytes(raw)


def main():
    os.umask(0o077)
    for f in ('b.md', 'source_b.json'):
        if sha(PREVIOUS/f) != sha(CATALOG/f):
            raise ValueError(f'Different V3-B sources for {f}')
        pin(HERE/f, (PREVIOUS/f).read_bytes())
    pin(HERE/'cohort.csv', (CATALOG/'cohort.csv').read_bytes())
    with (HERE/'cohort.csv').open() as stream:
        tasks = [(r['episode'], r['subset'], r['seed']) for r in csv.DictReader(stream)]
    if Counter(g for _,g,_ in tasks) != {'D':150,'E':150}:
        raise ValueError('Unexpected D/E split')
    shared = None
    for group,(expert,bench,n) in GROUPS.items():
        src, dst = CATALOG/group, HERE/group
        dst.mkdir(exist_ok=True)
        cfg = read(src/'candidate.json')
        for f in ('episodes.txt','native.json'):
            pin(dst/f,(src/f).read_bytes())
        ids = (dst/'episodes.txt').read_text().split()
        ref = read(dst/'native.json')
        ep = ref['episodes']
        fset = read(PREVIOUS/group.replace('300','150')/'native.json')['episodes']
        fingerprints = {i:(x['scene'],x['instruction']) for i,x in ep.items()}
        if (list(ep) != ids or len(set(ids)) != n or len(set(x['instruction'] for x in ep.values())) != n
                or [(i,ep[i]['subset'],'100') for i in ids] != tasks or set(ids) & set(fset)
                or {x['instruction'] for x in ep.values()} & {x['instruction'] for x in fset.values()}
                or (shared is not None and fingerprints != shared)
                or (ref['expert'],ref['benchmark'],ref['seed'],ref['budget']) != (expert,bench,100,500)
                or sha(ROOT/ref['source']) != ref['source_sha256']
                or cfg['prompt_sha256'] != sha(HERE/'b.md')
                or cfg['ids_sha256'] != sha(dst/'episodes.txt') or cfg['reference_sha256'] != sha(dst/'native.json')):
            raise ValueError(f'Unexpected paired inputs for {group}')
        shared = fingerprints
        cfg.update(max_recovery=CAP, recovery_reads=['spatiotemporal','progress'])
        pin(dst/'candidate.json',(json.dumps(cfg,indent=2)+'\n').encode())
        label = 'StreamVLN' if expert=='streamvln' else 'ASENA'
        if not (dst/'README.md').exists():
            (dst/'README.md').write_text(f'# {label} · 自建 Harness V3-B · RxR D、E\n\n按[接续协议](../README.md)独立运行 [300 条英语 Guide 任务](episodes.txt)，D、E 各 150 条。导航 seed 100，监督 seed 2。[同任务原版成绩](native.json)仅用于配对评分。\n')
        print(group,n,'native',sum(x['success'] for x in ep.values()),'F overlap: 0 IDs, 0 instructions')


if __name__ == '__main__':
    main()
