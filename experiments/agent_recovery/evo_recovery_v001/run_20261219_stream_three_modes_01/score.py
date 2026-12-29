"""Pair final three-option scores with StreamVLN R2, V2 and direct takeover."""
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
DIRECT=OUT.parent/'run_20261219_stream_direct_opennav100_01'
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
    alternate=read(DIRECT/'audit'/(key+'.json'))
    for field in ('episode','expert','scene','seed','before','base_spl','baseline_steps'):
        assert row[field]==alternate[field]
    assert row['interventions']<=row['alerts'] and row['probes']>=row['interventions']
    folder=OUT/'episodes'/('episode-'+key)
    result=read(folder/'result.json')
    ref=read(V2/'episodes'/folder.name/'result.json')
    direct=read(DIRECT/'episodes'/folder.name/'result.json')
    for field in ('episode_id','seed','instruction','scene','expert','budget'):
        assert result[field]==ref[field]==direct[field]
    trace=audit(folder)
    assert not trace['issues'] and trace['controller_reviews']==row['alerts']
    controls=[d for d in result['decisions'] if d['option']!='A']
    assert all(d.get('handoff_at') is None and not d['moves'] for d in result['decisions'] if d['option']=='A')
    assert all(d['handoff_option']=='C' and d['handoff_at']==d['effective_at']+len(d['moves'])
               and d['expert_input']['history']==[] for d in controls)
    ev=events(folder)
    takeovers=[e['frame'] for e in ev if e['kind']=='takeover']
    assert takeovers==[d['effective_at'] for d in controls]
    assert len([e for e in ev if e['kind']=='adopt'])==len(takeovers)
    raw_tools=[json.loads(line)['tool'] for p in folder.glob('alarm-*/try-*/context.jsonl')
               for line in p.read_text().splitlines() if 'tool' in json.loads(line)]
    assert set(raw_tools)<=set(('observe','memory','probe','move','handoff'))
    assert raw_tools.count('handoff')>=len(result['decisions'])
    row.update(trace)
    row.update({'v2_'+k:base[k] for k in ('after','spl','prefix_match','first_alarm','alerts','decisions',
        'interventions','external_each','external','first_control_to_score_s','zero_moves','probes','steps','requests','total_s')})
    row.update({'direct_'+k:alternate[k] for k in ('after','spl','prefix_match','first_alarm','alerts','decisions',
        'interventions','external_each','external','first_control_to_score_s','zero_moves','probes','steps','requests','total_s')})
    first,old=result['decisions'][:1],ref['decisions'][:1]
    row['v2_first_option']=base['decisions'].split()[0].split(':')[-1] if old else 'none'
    row['same_first_frame']=int(base['first_alarm']==row['first_alarm'])
    row['same_first_prefix']=int(first[0]['prefix']==old[0]['prefix']) if old and first else ''
    row['vs_v2']=row['after']-base['after']
    row['vs_direct']=row['after']-alternate['after']
    row['same_direct_alarm']=int(alternate['first_alarm']==row['first_alarm'])
    other=direct['decisions'][:1]
    row['same_direct_prefix']=int(first[0]['prefix']==other[0]['prefix']) if first and other else ''
    dump(cache,row)
    return row


def summarize(rows):
    a=common.summarize(rows)
    if not rows:
        return a
    a['modes']=a.pop('v2')
    a['direct']=dict(success=sum(r['direct_after'] for r in rows),
                 sr=sum(r['direct_after'] for r in rows)/len(rows),
                 spl=sum(r['direct_spl'] for r in rows)/len(rows))
    a['wins_vs_direct']=[r['episode'] for r in rows if r['vs_direct']==1]
    a['losses_vs_direct']=[r['episode'] for r in rows if r['vs_direct']==-1]
    a['matching_all_three']=sum(r['same_first_prefix']==1 and r['same_direct_prefix']==1 for r in rows)
    a['direct_alarm_cases']=sum(r['direct_alerts']>0 for r in rows)
    a['direct_control_cases']=sum(r['direct_interventions']>0 for r in rows)
    a['direct_motion_cases']=sum(r['direct_external']>0 for r in rows)
    a['v2']=dict(success=sum(r['v2_after'] for r in rows),
                 sr=sum(r['v2_after'] for r in rows)/len(rows),
                 spl=sum(r['v2_spl'] for r in rows)/len(rows))
    a['wins_vs_v2']=[r['episode'] for r in rows if r['vs_v2']==1]
    a['losses_vs_v2']=[r['episode'] for r in rows if r['vs_v2']==-1]
    a['different_first_frame']=[r['episode'] for r in rows if not r['same_first_frame']]
    a['both_alert']=sum(r['same_first_prefix']!='' for r in rows)
    a['matching_alarm_prefixes']=sum(r['same_first_prefix']==1 for r in rows)
    a['v2_alarm_cases']=sum(r['v2_alerts']>0 for r in rows)
    for k in ('direct_alerts','direct_probes','direct_interventions','direct_external','direct_zero_moves',
              'direct_steps','direct_total_s','v2_alerts','v2_probes','v2_interventions','v2_external','v2_zero_moves','v2_steps','v2_total_s',
              'reviews','raw_alarm_count','alarms_while_external','alarms_after_limit'):
        a[k]=sum(r[k] for r in rows)
    a['v2_control_cases']=sum(r['v2_interventions']>0 for r in rows)
    a['v2_motion_cases']=sum(r['v2_external']>0 for r in rows)
    a['choices']=dict(Counter(d.split(':')[-1] for r in rows for d in r['decisions'].split()))
    assert set(a['choices'])<=set(('A','C','EC')) and a['choices'].get('A',0)+a['interventions']==a['alerts']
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
                       'all_same_alarm':[r for r in rows if r['same_first_prefix']==1 and r['same_direct_prefix']==1],
                       'continued_only':[r for r in rows if r['alerts'] and not r['interventions']],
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
