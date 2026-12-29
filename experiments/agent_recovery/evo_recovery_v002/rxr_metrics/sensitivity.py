"""Report the full declared RxR set and its 95 traversable tasks side by side."""
import argparse
import csv
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
OUT=ROOT/'outputs'/BASE.relative_to(ROOT/'experiments')
sys.path[:0]=[str(HERE),str(BASE)]
from paired import describe,compare,table,dump
from check import BROKEN,SCENE
from metric import ENDPOINTS

ARMS={
   '36':'live native initial ninety arrival clear',
   '45':'live native clear arrival',
   '51':'live native always_new if_queued pooled',
   '55':'live native original history repeat manual pooled ninety clear',
   '56':'explore native live initial ninety arrival clear',
   '57':'selected native always manual pooled',
   'calibration':'admitted_score native live'}
FAMILY={'36':4,'45':3,'51':2,'55':5}


def rows(path):
    with path.open() as f:return list(csv.DictReader(f))


def source(n):
    if n=='calibration':
        assert (BASE/'analysis/calibration_evaluate.json').exists()
        return BASE/'analysis/calibration_evaluate.csv'
    p,=BASE.glob('run_*_'+n+'_*')
    assert (p/('eval_summary.json' if n=='51' else 'summary.json')).exists(),n
    return p/('eval.csv' if n=='51' else 'paired.csv')


def estimate(n):
    p=source(n)
    assert sha256((HERE/'endpoints.csv').read_bytes()).hexdigest()==ENDPOINTS
    ref={r['eid']:r for r in rows(HERE/'endpoints.csv')}
    records=[r for r in rows(p) if r['block']=='rxr']
    assert len(records)==len(ref)==100 and set(r['eid'] for r in records)==set(ref)
    arms=ARMS[n].split()
    items=[]
    for r in records:
        e=r['eid']
        q=ref[e]
        assert r['scene']==q['scene'] and r['seed']=='100'
        item=dict(eid=e,seed=100,scene=q['scene'],connected=int(q['connected']))
        for field in ('ever_off','alarm','physical','eligible','fixed_V_eligible','matched','aligned'):
            if r.get(field,'')!='':item[field]=int(r[field])
        for a in arms:
            item[a],item[a+'_spl']=int(r[a]),float(r[a+'_spl'])
            if not item['connected']:
                assert e in BROKEN and q['scene']==SCENE
                assert item[a]==item[a+'_spl']==0
        items.append(item)
    clean=[r for r in items if r['connected']]
    assert len(clean)==95
    summary=dict(study=n,input=sha256(p.read_bytes()).hexdigest())
    for flag in ('eligible','fixed_V_eligible'):
        if not any(flag in r for r in items):continue
        yes=[r for r in items if r.get(flag)]
        finite=[r for r in yes if r['connected']]
        summary[flag]=dict(original_n=len(yes),disconnected_ids=[r['eid'] for r in yes if not r['connected']],
             connected_n=len(finite),connected_scores={a:describe(finite,a) for a in arms})
        print(n,flag,len(yes),'including',len(yes)-len(finite),'disconnected')
    for label,g in [('full',items),('connected',clean)]:
        scores={a:describe(g,a) for a in arms}
        effect={a:compare(g,a,arms[0]) for a in arms[1:]}
        for m in ('p_scene','p_episode'):
            prior=0.
            targets=arms[1:1+FAMILY.get(n,0)]
            for j,key in enumerate(sorted(targets,key=lambda k:effect[k][m])):
                prior=max(prior,min(1.,(len(targets)-j)*effect[key][m]))
                effect[key][m+'_holm']=prior
        summary[label]=dict(scores=scores,comparisons=effect)
        print(n,label,' '.join(f"{a} {scores[a]['success']}/{len(g)} {scores[a]['sr']:.1%} {scores[a]['spl']:.4f}" for a in arms[:2]))
    for a in arms[1:]:
        for x in ['win','loss','p_scene','p_episode']:
            assert summary['full']['comparisons'][a][x]==summary['connected']['comparisons'][a][x]
    dump(HERE/(n+'.json'),summary)
    table(HERE/(n+'.csv'),items)


def utc(t):return datetime.fromtimestamp(t,timezone.utc).isoformat(timespec='milliseconds')


def interruption():
    # For the two aborted attempts, lock creation and the failure marker are both
    # on the same storage clock. A new attempt uses the recorded in-process duration.
    fp=source('36')
    root=OUT/fp.parent.name/'rxr/episodes'
    events=[]
    for r in rows(fp):
        if r['block']!='rxr' or not int(r['retries']):continue
        e=r['eid']
        folder=root/('episode-'+e)
        fail,=folder.glob('failure-*.json')
        a=json.loads(fail.read_bytes())
        b=json.loads((folder/'scored.json').read_bytes())
        assert a['error']=='AssertionError()' and e in BROKEN
        first=(folder/'worker.lock').stat().st_mtime
        abort=fail.stat().st_mtime
        done=(folder/'scored.json').stat().st_mtime
        active=b['experiment_seconds']
        assert first<abort<done and len(list(folder.glob('events-*.tar.gz')))==2
        events.append(dict(eid=e,seed=100,scene=SCENE,first_lock=utc(first),failed=utc(abort),
            failed_pid=fail.name.split('-')[1],failed_s_approx=abort-first,restart_pid=b['pid'],
            second_start=b['started'],successfully_recorded=b['ended'],retry_s=active,
            active_s_approx=abort-first+active,total_s_approx=done-first,
            paused_s_approx=done-abort-active,native=r['native'],native_spl=r['native_spl'],
            live=r['live'],live_spl=r['live_spl'],takeovers=r['live_takeovers'],moves=r['live_moves'],
            since_takeover=r['live_elapsed'],sol_full=None,sol_full_spl=None,sol_full_moves=None,sol_full_seconds=None))
    assert {r['eid'] for r in events}=={'740','1723'}
    table(HERE/'interrupted.csv',events)
    print('Interrupted 36',[(r['eid'],round(r['failed_s_approx'],1),round(r['retry_s'],1),round(r['total_s_approx'],1)) for r in events])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('studies',nargs='+',choices=list(ARMS))
    for n in p.parse_args().studies:
        estimate(n)
        if n=='36':interruption()
