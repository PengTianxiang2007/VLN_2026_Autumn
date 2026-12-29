"""Offline comparison. Use only predeclared development episode IDs before the full run."""
from pathlib import Path
from datetime import datetime, timezone
import json,sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
PROTO=HERE.parent/'run_20261219_stream_three_modes_01'
FIRST=OUT.parent/PROTO.name
FINAL=OUT.parent/'run_20261219_stream_three_full_01'
SCREEN=OUT.parent/'run_20261218_native_repeat_01'
sys.path.insert(0,str(PROTO))
import score as evaluator
from score import read,events,dump,write_csv

def ids_for(stage):
    assert stage in ('pilot','expand')
    ids=(SCREEN/'screen'/(stage+'.txt')).read_text().split()
    selected=set((SCREEN/'screen/development.txt').read_text().split())
    held=set((SCREEN/'reserved_shared/hard_test.txt').read_text().split())
    assert len(ids)==len(set(ids))=={'pilot':8,'expand':9}[stage]
    assert set(ids)<=selected and len(selected)==17 and not held&selected
    assert selected<=set((evaluator.DEV/'development.txt').read_text().split())
    assert not selected&set((evaluator.DEV/'confirm.txt').read_text().split())
    return ids

def source(tag):
    return FINAL if tag=='final' else OUT/tag

def check_isolation(run,manifest):
    """Check all completed cases, including retries, without accessing credentials."""
    relay=manifest['provider']=='navigation_relay'
    assert manifest['provider'] in ('codex_peng','navigation_relay')
    assert relay==(manifest['tag'] in {'t1_pilot','t1_expand','t2_pilot','t3_pilot'})
    launcher='codex-recovery/bin/codex-recovery' if relay else 'codex/bin/codex-peng'
    assert Path(manifest['recovery_launcher'])==ROOT.parents[2]/launcher
    if not relay:
        assert (manifest['reserve_percent'],manifest['pause_at_remaining'])==(5,6)
    count,completed=0,0
    for i in manifest['ids']:
        ep=run/'episodes'/('episode-'+i)
        if not (ep/'scored.json').exists():
            continue
        completed+=1
        sessions=list(ep.glob('alarm-*/try-*/session.json'))
        assert len(sessions)>=len(read(ep/'result.json')['decisions'])
        for f in sessions:
            record=read(f)
            assert record['launcher']==manifest['recovery_launcher']
            if relay:
                assert record['provider_id']==manifest['provider'] and record['isolated_home'] is True
            else:
                assert not record.get('isolated_home') and record.get('provider_id')!='navigation_relay'
            assert record['model']==manifest['model']=='gpt-6.2-sol'
            assert record['effort']==manifest['effort']=='high'
            count+=1
    dump(run/'isolation_audit.json',dict(complete=completed,sessions=count,provider=manifest['provider'],
             isolated=relay,launcher_checksums=manifest['isolation']))

def extract(tag):
    run=source(tag)
    manifest=read(run/'launch.json')
    if tag=='final':
        assert len(set(manifest['ids']))==100
        ids=manifest['ids']
    else:
        variant,stage=tag.split('_')
        assert variant in ('t1','t2','t3')
        ids=ids_for(stage)
        assert manifest['ids']==ids
    check_isolation(run,manifest)
    evaluator.OUT=evaluator.common.OUT=run
    for name in ('audit','comparison'):
        (run/name).mkdir(exist_ok=True)
    if tag=='final':
        evaluator.report()
        from importlib.util import spec_from_file_location, module_from_spec
        spec=spec_from_file_location('three_mode_progress',PROTO/'progress.py')
        progress=module_from_spec(spec)
        spec.loader.exec_module(progress)
        progress.OUT=run
        progress.run()
        return
    rows=[r for i in ids if (r:=evaluator.extract(i,manifest)) is not None]
    for r in rows:
        assert r['probes']>=r['interventions']
    return rows

def summary(tags):
    dest=OUT/('+'.join(tags))
    dest.mkdir(exist_ok=True)
    rows=[]
    seen=set()
    for tag in tags:
        assert tag.split('_')[0]==tags[0].split('_')[0]
        selected=extract(tag)
        for x in selected:
            assert x['episode'] not in seen
            seen.add(x['episode'])
            rows.append(x)
    s=evaluator.summarize(rows)
    s['seen_utc']=datetime.now(timezone.utc).isoformat()
    write_csv(dest/'paired.csv',rows)
    dump(dest/'summary.json',s)
    lines=['# StreamVLN · '+' + '.join(tags),'',s['seen_utc'],'']
    if rows:
        for name,k in [('原版','native'),('V2','v2'),('直接接管','direct'),(tags[0].split('_')[0].upper(),'modes')]:
            item=s[k]
            lines.append(f"- {name} {item['success']}/{len(rows)}（{item['sr']:.1%}），平均 SPL {item['spl']:.4f}")
    else:
        lines.append('各组暂无配对成绩，已评分 0 条。')
    lines+=['','同 ID 和 seed，含失败。外部动作和耗时取本候选。首接管后秒数包含交还后运行。无同条件 Sol 完全代走数据。','',
            '| ID | 原版 成败 / SPL | V2 | 直接接管 | 候选 | 接管 | 每次步数 | 累计 | 接管后秒数 | Sol 完全接管 |',
            '|---:|---|---|---|---|---:|---|---:|---:|---|']
    for r in rows:
        values=[f"{r[a]} / {r[b]:.4f}" for a,b in [('before','base_spl'),('v2_after','v2_spl'),('direct_after','direct_spl'),('after','spl')]]
        lines.append('| '+' | '.join(map(str,[r['episode'],*values,r['interventions'],r['external_each'].replace(' ',' + ') or '—',r['external'],r['first_control_to_score_s'] or '—','NA']))+' |')
    if len(tags)==1:
        active=[]
        run=source(tags[0])
        for f in sorted(run.glob('gpu?.json')):
            x=read(f)
            i=x.get('current')
            if not i or i in seen or i not in ids_for(tags[0].split('_')[1]):
                continue
            path=run/'episodes'/('episode-'+i)/'events.jsonl'
            steps=[]
            start=None
            if path.exists():
                for e in events(path.parent):
                    if e['kind']=='takeover':
                        steps.append(0)
                        if start is None:
                            start=e['seconds']
                    if e['kind']=='observation' and e['actor']=='external':
                        steps[-1]+=1
            elapsed='—' if start is None else f"{max(0,e['seconds']-start+time.time()-path.stat().st_mtime):.1f}"
            active.append(f"- {i} 接管 {len(steps)} 次，外部动作 {' + '.join(map(str,steps)) or '—'}，共 {sum(steps)} 步，首接管后约 {elapsed} 秒。")
        if active:
            lines+=['','## 截止时尚未评分','']+active
    (dest/'progress.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(s))

if __name__=='__main__':
    if sys.argv[1:]==['final']:
        extract('final')
    else:
        summary(sys.argv[1:])
