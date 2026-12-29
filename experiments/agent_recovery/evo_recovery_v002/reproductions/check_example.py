"""Check the public handoff implementation against a previously disclosed matched arm."""
from argparse import ArgumentParser
import csv
from pathlib import Path
import json
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
X=HERE.parent
Y=ROOT/'outputs'/X.relative_to(ROOT/'experiments')
OLD=Y/'run_20261226_13_heading'
sys.path.insert(0,str(ROOT))
from core.evo_handback import load_state
from scripts.evo_handback_example import PREFIX,RETURN,VIEWS,EID


def get(path):
    return json.loads(path.read_bytes())


def main(name):
    assert Path(name).name==name and name not in ('.','..')
    out=Y/'reproductions'/name
    a=get(out/'launch.json')
    assert a['protocol']['state']==load_state()
    plans=get(out/'commit.json')['plan']
    source=next(r for r in get(OLD/'heading.json') if r['eid']==EID)
    assert ''.join('SFLR'[i] for i in source['actions'])==PREFIX+RETURN
    with (X/OLD.name/'paired.csv').open() as f:
        old,=[r for r in csv.DictReader(f) if r['eid']==EID]
    for view,suffix in VIEWS.items():
        q=get(out/(view+'.json'))
        b=q['decision']
        assert plans[view]==b
        arm=b['arm']
        r=get(OLD/'episodes'/('episode-'+EID)/(view+'_'+arm+'.json'))
        assert q['seed']==100 and q['episode_id']==EID and q['scene']==source['scene']
        assert q['image']==r['point']['rgb'] and q['depth']==r['point']['depth']
        assert q['retained']==[i*len(PREFIX+RETURN)//8 for i in range(8)]
        assert q['slots']==(r['hashes'] if arm=='history' else [])
        assert b['slots']==(r['slots'] if arm=='history' else [])
        assert q['initial']==r['initial']
        assert q['actions']==PREFIX+RETURN+suffix+''.join('SFLR'[i] for i in r['actions'])
        assert q['success']==r['success'] and abs(q['spl']-r['spl'])<1e-6
        print(view,arm,'native',old['native'],old['native_spl'],'chosen',q['success'],q['spl'],
              'same actions',q['total_steps'],'external',q['moves'],'seconds',q['from_takeover'])


if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('name')
    main(parser.parse_args().name)
