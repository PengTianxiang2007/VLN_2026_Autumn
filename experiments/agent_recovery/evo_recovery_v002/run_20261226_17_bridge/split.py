"""Re-use the two locked transfer cohorts. No trajectory or label is read."""
import csv
import hashlib
import io
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
APP=HERE.parent/'run_20261226_05_transfer'
MOON=HERE.parent/'run_20261226_12_resume'
sys.path.insert(0,str(APP))
from partition import key,stable,normalize,write,task_list


def main():
    db,small,_=task_list()
    with (MOON/'partition.csv').open() as fp:rows=list(csv.DictReader(fp))
    with (APP/'partition.csv').open() as fp:prior=list(csv.DictReader(fp))
    phases={'first':48,'second':49,'open':100,'transfer':100,'holdout':100}
    assert {x['eid'] for x in rows if x['stage']=='open'}==small
    assert {x['eid'] for x in rows if x['stage'] in ('first','second')}=={x['eid'] for x in prior if x['split']=='development'}
    records=[]
    used=set();words=set()
    for phase,n in phases.items():
        ids=([r['eid'] for r in rows if r['stage']==phase] if phase!='holdout'
             else [r['eid'] for r in prior if r['split']=='holdout'])
        assert len(ids)==n
        paths={key(db[e]) for e in ids}
        texts={normalize(db[e]) for e in ids}
        assert not (paths&used or texts&words)
        used.update(paths);words.update(texts)
        if phase!='open':assert len(paths)==n
        for eid in sorted(ids,key=lambda e:(db[e]['scene_id'],int(e))):
            obj=db[eid]
            records.append(dict(eid=eid,stage=phase,scene=key(obj)[0],
                path=stable('evo-path-v1',key(obj)),text=stable('evonav-17-text-v1',normalize(obj))))
        print(phase,len(ids),len(paths),len(texts))
    assert len(records)==len({e['eid'] for e in records})==397
    buf=io.StringIO(newline='')
    w=csv.DictWriter(buf,records[0].keys(),lineterminator='\n')
    w.writeheader();w.writerows(records)
    write(HERE/'partition.csv',buf.getvalue())
    print(hashlib.sha256(buf.getvalue().encode()).hexdigest())


if __name__=='__main__':main()
