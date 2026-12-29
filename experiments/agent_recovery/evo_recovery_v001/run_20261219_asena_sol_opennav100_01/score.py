"""Read-only episodic evaluation after the simulation has committed its final score."""
from collections import Counter
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
from statistics import mean, median
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
NATIVE=OUT/'native'
DEV=HERE.parent/'run_20261218_m192_01'
sys.path.insert(0,str(DEV))
from pairs import paired, read, events


def write_csv(file, rows):
    if not rows:
        return
    tmp=file.with_suffix('.tmp')
    with tmp.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    tmp.replace(file)


def dump(path,obj):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    tmp.replace(path)


def extract(i,manifest):
    folder=OUT/'episodes'/('episode-'+i)
    stamp=folder/'scored.json'
    if not stamp.is_file() or not stamp.read_bytes().endswith(b'\n'):
        return None
    cache=OUT/'audit'/(i+'.json')
    if cache.exists():
        return read(cache)
    owner=read(OUT/'locks'/i/'owner.json')
    finished=read(stamp)
    assert finished['id']==i and finished['gpu']==owner['gpu'] and finished['pid']==owner['pid']
    base=NATIVE/folder.name
    native_stamp=read(base/'scored.json')
    assert native_stamp['id']==i and native_stamp['gpu']==owner['gpu']
    assert owner['utc']<=native_stamp['utc']<=finished['utc']
    native=read(base/'result.json')
    assert not native['branch'] and not native['takeovers'] and not native['model_calls']
    assert native['steps']<=manifest['budget']
    row=paired(folder,base)
    row.update(native_finished=native_stamp['utc'],native_stop_reason=native['stop_reason'])
    score=read(folder/'result.json')
    assert row['episode']==i and row['seed']==manifest['seed']
    assert row['expert']==manifest['expert'] and row['version']==manifest['policy'] and not score['branch']
    assert row['reused']==0 and row['interventions']<=manifest['max_interventions']
    assert all(len(d['moves'])<=manifest['max_moves'] for d in score['decisions'])
    assert all(d['next_actor']=='expert' for d in score['decisions'])
    sessions=[read(p) for p in folder.glob('alarm-*/try-*/session.json')]
    assert all((s['model'],s['effort'])==(manifest['model'],manifest['effort']) for s in sessions)
    assert len(sessions)>=len(score['decisions'])
    ev=events(folder)
    assert ev[0]['kind']=='observation' and ev[0]['frame']==0 and ev[0]['actor']=='start'
    assert (folder/'memory.json').is_file() and row['requests']>0
    first=next((e for e in ev if e['kind']=='review' and e['alarm']),None)
    if score['decisions']:
        assert first and first['end']==score['decisions'][0]['effective_at']
    row.update(gpu=owner['gpu'],started=owner['utc'],finished=finished['utc'],alerts=len(score['decisions']),
               sessions=len(sessions),first_alarm=(first['end'] if first is not None else ''),
               stop_reason=score['stop_reason'],stop_reviews=sum(e['kind']=='review' and e['stop'] for e in ev),
               accepted_stop=int(any(e['kind']=='observation' and e['actor']=='expert' and
                                     e['executed']=='stop' for e in ev)),
               external_forward=sum(m['action']=='forward' for d in score['decisions'] for m in d['moves']),
               checks_after_handback=sum(e['kind']=='review' and not e.get('during_recovery',False)
                 and any(d.get('handoff_at') is not None and d['handoff_at']<=e['end'] for d in score['decisions']) for e in ev),
               codex_errors=sum(e['kind']=='codex_error' for e in ev))
    row['external_turns']=row['external']-row['external_forward']
    dump(cache,row)
    return row


def summarize(rows):
    n=len(rows)
    if not n:
        return dict(n=0)
    def metric(success,spl):
        return dict(success=sum(r[success] for r in rows),sr=mean(r[success] for r in rows),
                    spl=mean(r[spl] for r in rows))
    a=dict(n=n,native=metric('before','base_spl'),v2=metric('after','spl'),
       recovered=[r['episode'] for r in rows if r['change']==1],
       lost=[r['episode'] for r in rows if r['change']==-1],
       prefix_discrepancies=[r['episode'] for r in rows if not r['prefix_match']],
       unverified_changes=[r['episode'] for r in rows if r['change'] and not (r['prefix_match'] and r['interventions'])],
       with_alert=sum(r['alerts']>0 for r in rows),with_intervention=sum(r['interventions']>0 for r in rows),
       with_motion=sum(r['external']>0 for r in rows),
       with_recheck=sum(r['checks_after_handback']>0 for r in rows),
       terminated_by_expert=sum(r['accepted_stop'] for r in rows),
       gpu_counts=dict(Counter(r['gpu'] for r in rows)),wall_s_median=median(r['total_s'] for r in rows))
    for k in ('steps','baseline_steps','alerts','interventions','zero_moves','external','external_forward',
              'external_turns','probes','requests','sessions','codex_errors','invalid','reused','total_s','native_s'):
        a[k]=sum(r[k] for r in rows)
    return a


def report():
    m=read(OUT/'launch.json')
    (OUT/'audit').mkdir(exist_ok=True)
    rows=[r for i in m['ids'] if (r:=extract(i,m)) is not None]
    assert len({(r['episode'],r['seed']) for r in rows})==len(rows)
    stats=summarize(rows)
    write_csv(OUT/'paired.csv',rows)
    stats['last_utc']=datetime.now(timezone.utc).isoformat()
    if stats['n']==100:
        assert {d.name for d in (OUT/'locks').iterdir()}==set(m['ids'])
        assert len(list((OUT/'episodes').glob('*/result.json')))==100
        assert len(list((OUT/'episodes').glob('*/scored.json')))==100
        assert len(list((OUT/'episodes').glob('*/memory.json')))==100
        # Read split membership only in the offline report after all trajectories are final.
        assert {f.parent.name for f in NATIVE.glob('*/scored.json')}=={'episode-'+i for i in m['ids']}
        groups={'development_50':DEV/'development.txt','reserved_50':DEV/'confirm.txt'}
        sets={k:set(p.read_text().split()) for k,p in groups.items()}
        assert all(len(v)==int(k.rsplit('_',1)[1]) for k,v in sets.items())
        assert sets['development_50']|sets['reserved_50']==set(m['ids'])
        assert not sets['development_50']&sets['reserved_50']
        stats['groups']={key:summarize([r for r in rows if r['episode'] in ids]) for key,ids in sets.items()}
        stats['stop_reasons']=dict(Counter(r['stop_reason'] for r in rows))
        stats['native_stop_reasons']=dict(Counter(r['native_stop_reason'] for r in rows))
        stats['elapsed_s']=(datetime.fromisoformat(max(r['finished'] for r in rows).replace('Z','+00:00'))-
                            datetime.fromisoformat(min(r['started'] for r in rows).replace('Z','+00:00'))).total_seconds()
    dump(OUT/'summary.json',stats)
    print(json.dumps({k:v for k,v in stats.items() if k!='groups'}))


if __name__=='__main__':
    report()
