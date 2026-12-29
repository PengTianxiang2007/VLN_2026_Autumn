"""Regenerate raw sensor frames for a local figure from sealed physical actions. No navigation inference."""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import math
import sys

X=Path(__file__).resolve().parents[1]
ROOT=X.parents[2]
Y=ROOT/'outputs'/X.relative_to(ROOT/'experiments')
SRC='run_20261226_13_heading'
OUT=Y/'figures/rgb1136'
sys.path[:0]=[str(ROOT)]
from core.evo_recovery.habitat import World,cohort
from core.evo_recovery.service import reserve
from scripts.evo_workers import enter,save,digest,utc


def read(p):return json.loads(p.read_bytes())
def stamp(image):return hashlib.sha256(image.tobytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--gpu',type=int,required=True)
    parser.add_argument('--worker',action='store_true')
    parser.set_defaults(expert='streamvln',benchmark='r2r',seed=100,budget=500,ids=['1136'])
    args=parser.parse_args()
    enter(X/'figures/replay1136.py',args)
    source=Y/SRC
    assert digest(source/'heading.json')==read(X/SRC/'selection.json')['sha256']
    r=next(v for v in read(source/'heading.json') if v['eid']=='1136')
    assert [r['t'],r['h'],r['side']]==[13,34,2]
    with (X/SRC/'paired.csv').open() as f:
        cases=[v['eid'] for v in csv.DictReader(f) if v['src']=='new' and not int(v['capped'])
          and [v[b+'_'+a] for b in ('aligned','side') for a in ('original','history')]==list('0110')]
    assert cases==['1136']
    OUT.mkdir(exist_ok=True,parents=True)
    report=dict(utc=utc(),source=digest(source/'heading.json'),seed=100,gpu=args.gpu,steps={},hashes={})
    with reserve(args.gpu,35000):
        import habitat
        cfg,ds=cohort(args)
        with habitat.Env(config=cfg,dataset=ds) as env:
            w=World(env,ds.episodes[0],100)
            for state in ('aligned','side'):
                path=source/'episodes/episode-1136'
                a=read(path/(state+'_original.json'))
                assert a['point']==read(path/(state+'_history.json'))['point']
                w.reset()
                assert r['original']==w.instruction
                seq=r['actions']+[2]*3+[2 if state=='side' else 3]*3
                assert len(seq)==40
                report['steps'][state]=seq
                for i in range(41):
                    assert not w.done and math.dist(w.env.sim.get_agent_state().position,a['xyz'][i])<1e-6
                    if i in a['slots']:
                        assert stamp(w.image())==a['hashes'][a['slots'].index(i)]
                    if (i in [13,34] or i in a['slots']) and state=='aligned':
                        w.image().save(OUT/f't{i}.png')
                    if i==40:
                        image=w.image()
                        assert stamp(image)==a['point']['rgb'] and stamp(w.obs['depth'])==a['point']['depth']
                        report['hashes'][state]=stamp(image)
                        image.save(OUT/(state+'.png'))
                    else:w.step(seq[i])
    report['ended']=utc()
    save(OUT/'record.json',report)
    print(report['hashes'],flush=True)


if __name__=='__main__':main()
