"""Account for the change from a controlled corrective handoff to an autonomous one."""
import argparse
from collections import Counter
import csv
from pathlib import Path
import sys
from statistics import median
import json
import tempfile

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path.insert(0,str(BASE))
from paired import describe,table,dump


def study(n):
    p,=BASE.glob(f'run_*_{n}_*')
    return p


def rows(n,name='paired.csv'):
    with (study(n)/name).open() as f:return list(csv.DictReader(f))


def open_selection():
    """Label the #36 OpenNav native arm using the frozen #03 first-departure replay."""
    sys.path.insert(0,str(study(52)))
    import held_positions as frozen
    import prepare
    assert Path(prepare.__file__).resolve()==frozen.dev.REFERENCE/'prepare.py'
    tasks=frozen.scenarios('r2r')
    w=frozen.Walker(frozen.ROOT)
    marks=[]
    with tempfile.TemporaryDirectory(dir='/tmp',prefix='evo-population-') as td:
        prepare.BASE=Path(td)
        for m in rows(36,'partition.csv'):
            if m['block']!='open':continue
            e=m['eid']
            ep=tasks[e]
            orig=frozen.baseline('open',m,ep)
            seq=orig['actions']
            w.replay(ep,seq,orig)
            d=prepare.BASE/('episode-'+e)
            d.mkdir()
            with (d/'events.jsonl').open('w') as f:
                for i,v in enumerate(seq,1):
                    f.write(json.dumps(dict(kind='observation',frame=i,executed=prepare.ACT['SFLR'.index(v)]))+'\n')
            r=prepare.generate(ep,w.nav)
            status=frozen.retain(r)
            assert r['scene']==m['scene'] and e==r['eid']
            marks.append(dict(src='open',scene=m['scene'],eid=e,t=r.get('t'),status=status,dh=r.get('dh'),
               h=r.get('h'),goal_dist=r.get('goal_dist'),seed=100,sha=frozen.digest(frozen.native('open',e))))
    assert len(marks)==100
    table(HERE/'population_open.csv',marks)
    return marks


def observation(m,rr,s,stage):
    assert m['eid']==s['eid']==rr['eid'] and m['scene']==s['scene']==rr['scene']
    assert int(s['seed'])==int(rr['seed'])==100
    status=m['status']
    left=(bool(m['t']) if status=='disconnected' else status!='never_left')
    u=int(status=='ready')
    t0=int(m['t']) if left else None
    alarm=int(s['alarm'])
    act=int(s['physical'])
    t=int(s['t']) if alarm else None
    aligned=int(s['aligned'] if stage!='train' else s['matched'])
    assert act<=alarm and int(s['native'])==int(rr['native'])
    if stage!='train':
        assert int(rr['ever_off'])==int(left)
        if left:assert int(rr['departure'])==t0
    dt=t-t0 if left and alarm else None
    pred='silent' if not alarm else 'never' if not left else 'before' if dt<0 else 'at' if dt==0 else 'later'
    out=dict(eid=s['eid'],scene=s['scene'],seed=100,stage=stage,status=status,ever=int(left),
         departure=t0,alarm_at=t,alarm=alarm,timing=pred,delay=dt,U=u,physical=act,matched=aligned,
         moves=int(s['moves']),native=int(s['native']),native_spl=float(s['native_spl']),
         live=int(s['live']),live_spl=float(s['live_spl']))
    if stage!='train':
        eligible=int(s['eligible'] or 0)
        assert eligible<=act
        if aligned:
            assert act==int(rr['physical']) and alarm==int(rr['alarm'])
            assert eligible==int(rr['ninety_eligible'] or 0)
            if eligible:assert left and dt>=0
        if status=='disconnected':eligible=0
        out.update(V=eligible,both=u*eligible,changed=int(s['original']!=s['history']),
                   choice=s['choice'],sector=s['sector'],uv=f'{u}{eligible}')
        for key in ('original','history','repeat'):
            out[key]=int(s[key])
            out[key+'_spl']=float(s[key+'_spl'])
        if not act:assert not out['changed']
    return out


def status(data):
    if not data:return dict(n=0)
    sd=[q['delay'] for q in data if q['delay'] is not None]
    return dict(n=len(data),scene_count=len({v['scene'] for v in data}),
        timing=Counter(v['timing'] for v in data),median_delay=median(sd) if sd else None,
        classification=Counter(v['status'] for v in data),
        **{k:sum(v[k] for v in data) for k in ('U','V','both','changed','alarm','physical','ever','matched','moves') if k in data[0]},
        **{k:describe(data,k) for k in ('native','live','original','history','repeat') if k in data[0]})


def assemble(mode):
    istrain=mode=='train'
    if istrain:
        assert (study(35)/'summary.json').exists()
        sel=rows(42,'selection.csv')
        assert len(sel)==1536
        source=rows(35)
        target=source
        stages=['train']
    else:
        assert all((study(n)/'summary.json').exists() for n in [36,55])
        locked=study(52)/'selection.csv'
        assert locked.exists()
        import hashlib
        out=BASE.parents[2]/'outputs'/study(52).relative_to(BASE.parents[2]/'experiments')
        assert hashlib.sha256(locked.read_bytes()).hexdigest()==json.loads((out/'seal.json').read_bytes())['selection']
        sel=rows(52,'selection.csv')+open_selection()
        assert len(sel)==300
        source=rows(36)
        target=rows(55)
        stages=['r2r','rxr','open']
    all_items=[]
    result={}
    for stage in stages:
        old={r['eid']:r for r in source if istrain or r['block']==stage}
        test={r['eid']:r for r in target if istrain or r['block']==stage}
        mask={r['eid']:r for r in sel if istrain or r['src']==stage}
        assert old.keys()==test.keys()==mask.keys() and len(old)==(1536 if istrain else 100)
        group=[observation(mask[e],old[e],test[e],stage) for e in old]
        all_items+=group
        split=dict(all=status(group))
        for k in ('U','V','both','physical','alarm','changed','matched'):
            if k in group[0]:split[k]=status([v for v in group if v[k]])
        for k in ('00','01','10','11'):
            if not istrain:split[k]=status([v for v in group if v['uv']==k])
        for k in ('never_left','near','ready','disconnected'):
            if k=='disconnected' and stage!='rxr':continue
            split[k]=status([v for v in group if v['status']==k])
        result[stage]=split
        print(stage,'U',split['U']['n'],'alarm',split['U'].get('alarm'),'physical',split['U'].get('physical'),
              'V',split['all'].get('V'),'both',split['all'].get('both'),'timing',split['U'].get('timing'))
    table(HERE/f'population_{mode}.csv',all_items)
    dump(HERE/f'population_{mode}.json',result)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['train','test'])
    assemble(p.parse_args().mode)
