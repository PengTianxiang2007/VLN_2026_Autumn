"""Monitor only the original three queues. No model calls, GPU operations or automatic trial launch."""
import csv
import datetime as dt
import fcntl
import json
import os
from pathlib import Path
import statistics
import sys
import time

HERE = Path(__file__).resolve().parent
RUN = HERE.parent
ROOT = RUN.parents[3]
OUT = ROOT/'outputs'/RUN.relative_to(ROOT/'experiments')
SAVE = OUT/'overnight'
HIST = Path('agent_recovery/evo_recovery_v001')
T2 = ROOT/'experiments'/HIST/'run_20261219_stream_three_full_01'/'paired.csv'
HARN = ROOT/'outputs'/HIST/'t2_harness/run_20261219_stream_t2_codebot_sol_high_02b/episodes'
GROUPS = ('v1','v2','v3')
IDS = (RUN/'v3/episodes.txt').read_text().split()
assert len(IDS)==len(set(IDS))==100
assert all((RUN/g/'episodes.txt').read_text().split()==IDS for g in GROUPS)


def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')


def read(p):
    return json.loads(p.read_bytes())


def save(p, obj):
    tmp = p.with_name('.'+p.name+'.'+str(os.getpid()))
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1, allow_nan=False)+'\n')
    tmp.replace(p)


def paired(p):
    with p.open() as f:
        rows = list(csv.DictReader(f))
    assert len({r['episode'] for r in rows}) == len(rows)
    assert all(r['seed']=='100' and r['episode'] in IDS for r in rows)
    return {r['episode']:r for r in rows}


def historical():
    path=SAVE/'history.json'
    if path.exists():
        return read(path)
    table=paired(T2)
    assert set(table)==set(IDS)
    result={}
    for eid in IDS:
        t=table[eid]
        p=HARN/('episode-'+eid)
        assert (p/'scored.json').is_file()
        r=read(p/'result.json')
        assert (r['expert'],r['scene'],r['seed'],str(r['episode_id']))==('streamvln',t['scene'],100,eid)
        result[eid] = dict(original=[int(t['before']),float(t['base_spl'])],
                           t2=[int(t['after']),float(t['spl'])], t2_02b=[r['success'],r['spl']])
    save(path,result)
    return result


def stats(data):
    if not data:
        return dict(n=0, success=0, sr=None, spl=None)
    wins=sum(p[0] for p in data)
    return dict(n=len(data), success=wins, sr=round(wins/len(data),5),
                spl=round(statistics.mean(p[1] for p in data),6))


def combine(history, scores, ids):
    m={key:stats([history[i][key]for i in ids]) for key in ('original','t2','t2_02b')}
    for v,records in scores.items():
        m[v]=stats([(int(records[i]['success']),float(records[i]['spl'])) for i in ids])
        m[v]['rescued']=sum(int(records[i]['success'])>history[i]['original'][0] for i in ids)
        m[v]['harmed']=sum(int(records[i]['success'])<history[i]['original'][0] for i in ids)
    return m


def progress(v):
    p=OUT/v
    s=read(p/'status.json')
    now=time.time()
    workers=[]
    for tag,pid in s['active'].items():
        worker=p/'workers'/tag
        f=next(worker.glob('worker-*.json'),None)
        w=read(f) if f else {}
        a=dict(pid=pid,alive=Path('/proc',str(pid)).is_dir(),phase=w.get('phase'),episode=w.get('episode'))
        if w.get('episode') and w.get('attempt'):
            d=p/'episodes'/w['episode']/w['attempt']
            if (d/'start.json').exists():
                a['seconds']=round(now-read(d/'start.json')['start'])
            ev=d/'events.jsonl'
            if ev.exists():
                files=[ev,*d.glob('alarm-*/turns.jsonl'),*d.glob('alarm-*/recovery/context.jsonl')]
                a['silent_s']=round(now-max(f.stat().st_mtime for f in files))
                with ev.open('rb')as f:
                    f.seek(max(0,ev.stat().st_size-80000))
                    lines=f.read().splitlines()
                for line in reversed(lines):
                    try:r=json.loads(line)
                    except ValueError:continue
                    if 'last' not in a:a['last']=r.get('tool',r.get('job',r.get('kind')))
                    if 'frame' in r:
                        a['frame']=r['frame']
                        break
        workers.append(a)
    return dict(phase=s['phase'],dispatcher=s['pid'],alive=Path('/proc',str(s['pid'])).exists(),
                scored=s['scored'],errors=s['worker_errors'],exhausted=s['exhausted'],
                halt=(p/'halt.json').exists(),status_age_s=round(now-(p/'status.json').stat().st_mtime),
                workers=workers)


def snapshot(history):
    queues={g:progress(g) for g in GROUPS}
    scores={g:paired(RUN/g/'paired.csv') if (RUN/g/'paired.csv').is_file() else {}for g in GROUPS}
    for records in scores.values():
        for i,r in records.items():
            b=history[i]['original']
            assert int(r['before'])==b[0] and abs(float(r['base_spl'])-b[1])<1e-6
    common=sorted(set.intersection(*(set(v)for v in scores.values())),key=IDS.index)
    result=dict(utc=utc(),queues=queues,common=combine(history,scores,common),
                matched={v:combine(history,{v:r},list(r))for v,r in scores.items()})
    result['complete']=len(common)==100 and all(q['phase']=='complete' for q in queues.values())
    save(SAVE/'latest.json',result)
    return result


def run():
    os.umask(0o077)
    SAVE.mkdir(exist_ok=True)
    with (SAVE/'watch.lock').open('a')as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        history=historical()
        previous=None
        while True:
            try:
                state=snapshot(history)
                signal=[(v,q['phase'],q['scored'],q['errors'],q['halt'],q['exhausted']) for v,q in state['queues'].items()]
                if previous!=signal:
                    with (SAVE/'timeline.jsonl').open('a')as f:
                        print(json.dumps(state,separators=(',',':')),file=f)
                    print(utc(),signal,flush=True)
                    previous=signal
                if state['complete']:
                    for v in GROUPS:
                        for eid in IDS:
                            r=read(OUT/v/'episodes'/eid/'scored.json')['result']
                            assert (str(r['episode_id']),r['seed'],r['expert'],r['version'])==(eid,100,'streamvln','codex_branch_'+v)
                    save(SAVE/'ready.json',state)
                    return
            except (OSError,ValueError,KeyError) as error:
                print(utc(),type(error).__name__,str(error)[:180],flush=True)
            time.sleep(45)


if __name__=='__main__':
    run()
