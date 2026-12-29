"""Seal both angle choices without reading intervention outcomes for the 63 return points."""
from collections import Counter
import csv
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
BASE=HERE.parent
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
TRAIN=BASE/'run_20261226_42_interface_train'
INPUT=BASE/'run_20261226_26_suffix'
TRANSFER=BASE/'run_20261226_40_alignment'
MATCH=OUT.parent/INPUT.name/'eval/prefixes.json'
EXPECTED='7c83f1c3353a14d68a8312b11e4f351c7b8eb9589158f75ce5d288a933b905f2'
FACES='186a4790728debb8f840e114becc15a8988319e5e42873f47164ca8d3b0038a5'
sys.path[:0]=[str(ROOT),str(TRAIN)]
import design as dev
from design import read,digest,save,once,table,keys,YAW,side,sector,controller,COLD,WARM,hash_json,utc
from report_interface import certify


def positions():
    assert digest(MATCH)==EXPECTED
    with (INPUT/'eval.csv').open() as f:db={r['eid']:r for r in csv.DictReader(f)}
    with (dev.STRUCTURE/'partition.csv').open() as f:scenes={r['scene'] for r in csv.DictReader(f)}
    known=read(dev.OUT.parent/dev.DIRECTION.name/'heading.json')
    assert len(db)==200 and len(known)==82
    assert not scenes.intersection(r['scene'] for r in db.values())
    result=[]
    for r in read(MATCH):
        e=r['eid']
        if r['goal_dist']<3:continue
        assert r['h']+6<500 and r['h']-r['t']+6<=64 and 1 in r['actions'][r['t']:]
        m=db[e]
        assert m['status']=='ready' and m['scene']==r['scene'] and float(m['goal_dist'])==r['goal_dist']
        assert int(m['t'])==r['t'] and int(m['h'])==r['h']
        r.update(side=side(e,r['scene']),sh=float(m['sh']),dt=float(m['dt']),dh=float(m['dh']),
                 src=m['group'],source=m['source'],sha=m['sha'])
        result.append(r)
    assert len(result)==len(set(q['eid'] for q in result))==63
    assert not {q['eid'] for q in result}.intersection(q['eid'] for q in known)
    return result


def application(eid,state,cell,angle,policy):
    return dict(eid=eid,state=state,sector=cell,angle=angle,chosen=policy['choices'][cell],
                fixed_rule=WARM if cell=='straight' else COLD,pooled=policy['pooled'])


def assign(bank,rows):
    ctl=controller(bank)
    labels=[application(r['eid'],st,*keys(r,st),ctl) for r in rows for st in YAW]
    actual=OUT.parent/TRANSFER.name/'cases.json'
    assert digest(actual)==FACES
    secondary=[application(r['eid'],st,*sector(r[st]),ctl) for r in read(actual)
                for st in ('arrival','correction')]
    assert len(labels)==126 and len(secondary)==158
    return dict(terminal=hash_json(bank),controls=ctl,committed=labels,secondary=secondary)


def main(prepare):
    data=positions()
    OUT.mkdir(parents=True,exist_ok=True)
    once(OUT/'positions.json',data)
    print('input',digest(OUT/'positions.json'),len(data),Counter(q['src'] for q in data))
    print('sectors',Counter((st,keys(r,st)[0]) for r in data for st in YAW))
    if prepare:return
    bank,history=certify()
    assert len(history)==4 and digest(dev.checkpoint(4)) and (dev.HERE/'summary.json').is_file()
    body=assign(bank,data)
    path=OUT/'choices.json'
    once(path,body)
    lock=OUT/'published.json'
    if not lock.is_file():save(lock,dict(utc=utc(),positions=digest(OUT/'positions.json'),
                    choices=digest(path),checkpoint=digest(dev.checkpoint(4))))
    assert read(lock)['choices']==digest(path)
    print('policy',controller(bank),digest(path),Counter(q['chosen'] for q in body['committed']))


if __name__=='__main__':
    assert sys.argv[1:] in (['prepare'],['seal'])
    main(sys.argv[1]=='prepare')
