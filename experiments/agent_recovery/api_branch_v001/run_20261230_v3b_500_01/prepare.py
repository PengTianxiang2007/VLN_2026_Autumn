"""Pin the same native scores and Codex references without importing replay decisions."""
from pathlib import Path
import csv
import hashlib
import json
import os

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
OLD = HERE.parent.parent/'codex_branch_v002'
TRANSFER = OLD/'run_20261230_v3b_transfer_01'
FULL = OLD/'run_20261229_v3_prompt_01/b_full'
ABL = OLD/'run_20261230_v3b_opennav_memory_01'
PREV = ROOT/'outputs'/ABL.relative_to(ROOT/'experiments')
GROUPS = {'stream_open100': ('streamvln', 'opennav100', 100),
          'asena_open100': ('asenavln', 'opennav100', 100),
          'stream_rxr150': ('streamvln', 'rxr', 150),
          'asena_rxr150': ('asenavln', 'rxr', 150)}
CAP = 15


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def pin(p, data):
    if p.exists():
        if p.read_bytes()!=data:
            raise ValueError('Pinned file changed: '+str(p))
    else:
        p.write_bytes(data)


def main():
    os.umask(0o077)
    for file in ('source_b.json','b.md'):
        pin(HERE/file,(TRANSFER/file).read_bytes())
    paired = {}
    for group,(expert,benchmark,n) in GROUPS.items():
        folder = HERE/group
        folder.mkdir(exist_ok=True)
        src = FULL if group=='stream_open100' else TRANSFER/group
        # Only the native score table is shared with the ablation; no filtered configuration.
        base = ABL/'no_spatiotemporal' if src==FULL else src
        pin(folder/'episodes.txt',(src/'episodes.txt').read_bytes())
        pin(folder/'native.json',(base/'native.json').read_bytes())
        pin(folder/'codex.csv',(src/'paired.csv').read_bytes())
        ids = (folder/'episodes.txt').read_text().split()
        native = read(folder/'native.json')
        with (folder/'codex.csv').open() as f:
            rows = list(csv.DictReader(f))
        if (len(ids)!=n or len(set(ids))!=n or ids!=list(native['episodes']) or
                [r['episode'] for r in rows]!=ids or paired.setdefault(benchmark,ids)!=ids):
            raise ValueError('Cohort mismatch: '+group)
        for row in rows:
            ref = native['episodes'][row['episode']]
            if (row['seed']!='100' or int(row['before'])!=ref['success'] or
                    abs(float(row['base_spl'])-ref['spl'])>1e-6):
                raise ValueError('Unmatched reference: '+row['episode'])
        cfg = dict(prompt='b',prompt_sha256=sha(HERE/'b.md'),tier='default',pairs=4,
                   expert=expert,benchmark=benchmark,n=n,max_recovery=CAP,
                   reference_sha256=sha(folder/'native.json'),ids_sha256=sha(folder/'episodes.txt'),
                   codex_sha256=sha(folder/'codex.csv'),codex_reference=str(src.relative_to(ROOT)),
                   recovery_reads=['spatiotemporal','progress'])
        pin(folder/'candidate.json',(json.dumps(cfg,indent=2)+'\n').encode())
        if not (folder/'README.md').exists():
            label = ('StreamVLN' if expert=='streamvln' else 'ASENA')+' '+('RxR F' if benchmark=='rxr' else 'OpenNav')
            (folder/'README.md').write_text(f'# {label} · API V3-B\n\n2026-12-30 UTC。按[500 条协议](../README.md)独立运行 {n} 条，导航 seed 100，监督 seed 2。保留[原任务顺序](episodes.txt)、[原版成绩](native.json)和[Codex 配对表](codex.csv)。使用完整记忆。\n')
        print(group,len(rows),'native',sum(int(r['before']) for r in rows),'codex',sum(int(r['success']) for r in rows))


if __name__=='__main__':
    main()
