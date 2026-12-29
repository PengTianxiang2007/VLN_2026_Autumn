"""Reveal only the outcome of the irrevocably allocated action; log allocation before reading it."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
PARENT=HERE.parent/'run_20261226_17_bridge'
sys.path[:0]=[str(ROOT),str(PARENT),str(HERE.parent)]
from core.evo_bridge.single import MODES,act,empty,opportunities,restore,update
from core.evo_continuation.episode import hash_json
from scripts.evo_workers import save,utc,digest
from run import groups,path,STAGES,read
from paired import table


def reveal(record,chosen,channel):
    if channel=='local':
        return {'unknown':None,'progress':1,'relapse':0}[record['outcomes'][chosen]['feedback']]
    assert channel=='terminal'
    return record['outcomes'][chosen]['success']


def block(source,bank,stage,channel,commit):
    assert stage in (0,1)
    assigned=[];observations=[]
    for i,(eid,s) in enumerate(source):
        opts=s['available']
        place,actions=opportunities(opts)
        label=act(bank,opts,stage=stage,index=i)
        assert label in opts
        mode=MODES[actions.index(label)] if place else None
        row=dict(stage=stage,index=i,eid=eid,channel=channel,context=place,mode=mode,assigned=label,
                 prior=hash_json(bank))
        commit(row)
        if place:
            row['feedback']=reveal(s,label,channel)
            observations.append((place,mode,row['feedback']))
        assigned.append(row)
    return update(bank,observations),assigned


def checkpoint(k,stream):
    return OUT/stream/('G%d.json'%k)


def save_once(p,value):
    if p.exists():assert read(p)==value
    else:
        p.parent.mkdir(parents=True,exist_ok=True)
        save(p,value)


def main():
    blocks=groups()
    assert list(map(len,blocks))==[48,49,100,100,100]
    files=[HERE/'masked.py',HERE/'report_one.py',ROOT/'core/evo_bridge/single.py',
           PARENT/'run.py',PARENT/'partition.csv',PARENT/'report.py']
    save_once(OUT/'schema.json',{str(f.relative_to(ROOT)):digest(f) for f in files})
    for channel in ('local','terminal'):
        bank=empty()
        save_once(checkpoint(0,channel),bank)
        ledger=[]
        for k,dev in enumerate(blocks[:2]):
            if not all((path(k,e)/'scored.json').is_file() for e in dev):
                print(channel,'waiting for',STAGES[k]);break
            def stream():
                for e in dev:
                    s=read(path(k,e)/'scored.json')
                    assert (s['eid'],s['seed'],s['block'])==(e,100,STAGES[k])
                    yield e,s
            def commit(record):
                save_once(OUT/channel/'assigned'/('stage%d-%03d.json'%(k,record['index'])),record)
            bank,rows=block(stream(),bank,k,channel,commit)
            ledger.extend(rows)
            save_once(checkpoint(k+1,channel),bank)
            print(channel,'G'+str(k+1),bank)
        if len(ledger)==97:
            table(HERE/f'{channel}_revealed.csv',ledger)
            save_once(HERE/f'{channel}_frozen.json',dict(protocol='single',counts=bank))
            published=OUT/channel/'published.json'
            if not published.exists():save(published,dict(policy=hash_json(bank),utc=utc()))


if __name__=='__main__':main()
