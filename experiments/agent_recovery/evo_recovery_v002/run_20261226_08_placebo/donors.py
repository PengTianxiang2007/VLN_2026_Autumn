"""Off-policy sham history controls. No instructions or outcome fields from any donor."""
import hashlib
import json
from pathlib import Path
import sys
from concurrent.futures import ThreadPoolExecutor

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
BASE=OUT.parent.parent/'evo_recovery_v001/run_20261218_native_repeat_01/round2'
ORACLE=OUT.parent/'run_20261226_03_oracle'
MEMORY=OUT.parent/'run_20261226_06b_state'
sys.path.insert(0,str(ROOT))
from core.evo_handoff.stream import sample_before


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    data=json.loads((ORACLE/'matched.json').read_bytes())
    assert len(data)==60
    order=sorted(data,key=lambda r:(r['scene'],int(r['eid'])))
    def assign(i):
        r=order[i]; donor=order[(i+30)%60]
        assert donor['scene']!=r['scene']
        ids=sample_before(donor['t'])
        hashes=[sha(BASE/('episode-'+donor['eid'])/'rgb'/f'{j:04d}.png') for j in ids]
        return r['eid'],dict(eid=donor['eid'],scene=donor['scene'],ids=ids,sha256=hashes)
    with ThreadPoolExecutor(4) as pool:control=dict(pool.map(assign,range(60)))
    assert len({q['eid'] for q in control.values()})==60
    content=json.dumps(control,indent=1)+'\n'
    dst=HERE/'donors.json'
    if dst.exists():assert dst.read_text()==content
    else:
        with dst.open('x') as f:f.write(content)
    print(len(control),sha(dst))


if __name__=='__main__':main()
