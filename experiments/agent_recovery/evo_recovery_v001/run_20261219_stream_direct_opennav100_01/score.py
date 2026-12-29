"""Pair final direct-handoff scores with StreamVLN R2 and the original end-to-end V2."""
from collections import Counter
from datetime import datetime, timezone
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
import json
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
V2=OUT.parent/'run_20261218_sol_opennav100_01'
A=HERE.parent/'run_20261219_asena_sol_opennav100_01'
DEV=HERE.parent/'run_20261218_m192_01'
spec=spec_from_file_location('v2_audit',HERE.parent/V2.name/'score.py')
common=module_from_spec(spec)
spec.loader.exec_module(common)
common.OUT=OUT
read,events,write_csv,dump=common.read,common.events,common.write_csv,common.dump
sys.path.insert(0,str(A))
from timeline import audit


def extract(key,manifest):
    cache=OUT/'comparison'/(key+'.json')
    if cache.exists():
        return read(cache)
    row=common.extract(key,manifest)
    if row is None:
        return
    base=read(V2/'audit'/(key+'.json'))
    for field in ('episode','expert','scene','seed','before','base_spl','baseline_steps'):
        assert row[field]==base[field]
    assert row['probes']==0 and row['interventions']==row['alerts']
    folder=OUT/'episodes'/('episode-'+key)
    result=read(folder/'result.json')
    ref=read(V2/'episodes'/folder.name/'result.json')
    for field in ('episode_id','seed','instruction','scene','expert','budget'):
        assert result[field]==ref[field]
    trace=audit(folder)
    assert not trace['issues'] and trace['controller_reviews']==row['alerts']
    assert all(d['option']!='A' and d['handoff_at']==d['effective_at']+len(d['moves'])
               and d['expert_input']['history']==[] for d in result['decisions'])
    ev=events(folder)
    takeovers=[e['frame'] for e in ev if e['kind']=='takeover']
    assert takeovers==[d['effective_at'] for d in result['decisions']]
    assert len([e for e in ev if e['kind']=='adopt'])==len(takeovers)
    raw_tools=[json.loads(line)['tool'] for p in folder.glob('alarm-*/try-*/context.jsonl')
               for line in p.read_text().splitlines() if 'tool' in json.loads(line)]
    assert set(raw_tools)<=set(('observe','memory','move','handoff'))
    assert raw_tools.count('handoff')>=len(takeovers)
    row.update(trace)
    row.update({'v2_'+k:base[k] for k in ('after','spl','prefix_match','first_alarm','alerts','decisions',
        'interventions','external_each','external','first_control_to_score_s','zero_moves','probes','steps','requests','total_s')})
    first,old=result['decisions'][:1],ref['decisions'][:1]
    row['v2_first_option']=base['decisions'].split()[0].split(':')[-1] if old else 'none'
    row['same_first_frame']=int(base['first_alarm']==row['first_alarm'])
    row['same_first_prefix']=int(first[0]['prefix']==old[0]['prefix']) if old and first else ''
    row['vs_v2']=row['after']-base['after']
    dump(cache,row)
    return row


def summarize(rows):
    a=common.summarize(rows)
    if not rows:
        return a
    a['direct']=a.pop('v2')
    a['v2']=dict(success=sum(r['v2_after'] for r in rows),
                 sr=sum(r['v2_after'] for r in rows)/len(rows),
                 spl=sum(r['v2_spl'] for r in rows)/len(rows))
    a['wins_vs_v2']=[r['episode'] for r in rows if r['vs_v2']==1]
    a['losses_vs_v2']=[r['episode'] for r in rows if r['vs_v2']==-1]
    a['different_first_frame']=[r['episode'] for r in rows if not r['same_first_frame']]
    a['both_alert']=sum(r['same_first_prefix']!='' for r in rows)
    a['matching_alarm_prefixes']=sum(r['same_first_prefix']==1 for r in rows)
    a['v2_alarm_cases']=sum(r['v2_alerts']>0 for r in rows)
    for k in ('v2_alerts','v2_probes','v2_interventions','v2_external','v2_zero_moves','v2_steps','v2_total_s',
              'reviews','raw_alarm_count','alarms_while_external','alarms_after_limit'):
        a[k]=sum(r[k] for r in rows)
    a['v2_control_cases']=sum(r['v2_interventions']>0 for r in rows)
    a['v2_motion_cases']=sum(r['v2_external']>0 for r in rows)
    a['choices']=dict(Counter(d.split(':')[-1] for r in rows for d in r['decisions'].split()))
    return a


def report():
    manifest=read(OUT/'launch.json')
    for d in ('audit','comparison'):
        (OUT/d).mkdir(exist_ok=True)
    rows=[x for key in manifest['ids'] if (x:=extract(key,manifest)) is not None]
    assert len(rows)==len({(r['episode'],r['seed']) for r in rows})
    write_csv(OUT/'paired.csv',rows)
    s=summarize(rows)
    if s['n']==100:
        assert {p.name for p in (OUT/'locks').iterdir()}==set(manifest['ids'])
        for name in ('result.json','scored.json','memory.json'):
            assert len(list((OUT/'episodes').glob('*/'+name)))==100
        sets={k:set((DEV/f).read_text().split()) for k,f in
              (('development_50','development.txt'),('reserved_50','confirm.txt'))}
        assert all(len(v)==50 for v in sets.values())
        assert set.union(*sets.values())==set(manifest['ids'])
        groups={k:[r for r in rows if r['episode'] in members] for k,members in sets.items()}
        groups.update({'alert':[r for r in rows if r['alerts']],
                       'no_alarm':[r for r in rows if not r['alerts']],
                       'same_alarm':[r for r in rows if r['same_first_prefix']==1],
                       'v2_first_continue':[r for r in rows if r['v2_first_option']=='A'],
                       'v2_first_takeover':[r for r in rows if r['v2_first_option'] not in ('A','none')],
                       'stop_first':[r for r in rows if r['first_alarm_kind']=='stop'],
                       'navigation_first':[r for r in rows if r['first_alarm_kind']=='navigation'],
                       'stationary_only':[r for r in rows if r['interventions'] and not r['external']],
                       'motion':[r for r in rows if r['external']]})
        s['groups']={k:summarize(items) for k,items in groups.items()}
        s['elapsed_s']=(datetime.fromisoformat(max(r['finished'] for r in rows).replace('Z','+00:00'))-
                        datetime.fromisoformat(min(r['started'] for r in rows).replace('Z','+00:00'))).total_seconds()
    s['last_utc']=datetime.now(timezone.utc).isoformat()
    dump(OUT/'summary.json',s)
    print(json.dumps({k:v for k,v in s.items() if k!='groups'}))


if __name__=='__main__':
    report()
