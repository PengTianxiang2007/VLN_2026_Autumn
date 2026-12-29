"""Publish an immutable G4 from four chained updates. Reads no episode outcomes."""
from argparse import ArgumentParser
from pathlib import Path
import hashlib
import json

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[3]
OUT = ROOT/'outputs/agent_recovery/evo_recovery_v002'
RELEASES = {
    'angle': ('run_20261226_35_scenes','G4.json'),
    'release': ('run_20261226_44_reconsider','release_G4.json'),
    'interface': ('run_20261226_42_interface_train','interface_G4.json'),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def policy(state):
    return digest(json.dumps(state,sort_keys=True,ensure_ascii=False).encode())


def emit(path, payload):
    if path.is_file():
        if path.read_bytes()!=payload:
            raise ValueError('Altered release, leaving existing file intact: '+str(path))
    else:
        with path.open('xb') as f:f.write(payload)


def export(controller, expected):
    source, statefile = RELEASES[controller]
    src = OUT/source
    last = json.loads((src/'G0.json').read_bytes())
    chain = []
    for i in range(1,5):
        record = (src/f'update{i}.json').read_bytes()
        step = json.loads(record)
        data = (src/f'G{i}.json').read_bytes()
        current = json.loads(data)
        if controller=='interface':
            released = json.loads((src/f'released-{i}.json').read_bytes())
            if (step['generation']!=i or released['policy']!=policy(current) or
                    step['from_policy']!=policy(last) or step['policy']!=policy(current)):
                raise ValueError(f'Broken interface chain at G{i}')
            chain.append(dict(utc=released['utc'],n=step['observations'],input=step['from_policy'],
                              output=step['policy'],signal=step['digest'],record=digest(record),state=digest(data)))
            last=current
            continue
        if (step['block']!=i-1 or step['n']!=384 or step['before']!=policy(last)
                or step['after']!=policy(current)):
            raise ValueError(f'Broken state chain, G{i}')
        chain.append(dict(utc=step['utc'],n=step['n'],input=step['before'],output=step['after'],
                          signal=step['log'],record=digest(record),state=digest(data)))
        last=current
    if digest(data)!=expected:raise ValueError('Mismatch with approved G4 file digest')
    info=dict(source=source,controller=controller,state=statefile,sha256=digest(data),policy=policy(last),
              chain=chain,launch=digest((src/'launch.json').read_bytes()))
    target=BASE/statefile
    emit(target,data)
    emit(target.with_suffix('.source.json'),(json.dumps(info,indent=1)+'\n').encode())
    print(target,info['sha256'],info['policy'])


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('controller',choices=RELEASES)
    parser.add_argument('sha256')
    args=parser.parse_args()
    export(args.controller,args.sha256)
