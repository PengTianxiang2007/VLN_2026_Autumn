"""Join immutable decisions with historical outcome proxies after inference only."""
import csv
import json
import statistics
from collections import Counter

from common import HERE, OUT, MDW, read, save, digest, utc, MODEL, EFFORT


def pct(a,b):
    return f'{a}/{b}（{a/b:.1%}）' if b else '—'


def load_line(path):
    if path.exists():
        return [json.loads(line) for line in path.read_text().splitlines() if line]
    return []


def collect():
    frozen = read(HERE/'launch.json')
    assert digest(OUT/'manifest.json') == frozen['manifest']
    assert digest(OUT/'policy.json') == frozen['policy']
    source = MDW/'final/paired.csv'
    with source.open(encoding='utf-8-sig', newline='') as f:
        records = [x for x in csv.DictReader(f) if x['variant']=='MDW' and x['tag'].startswith('open_')]
    scores = {x['tag']:x for x in records}
    assert len(scores) == len(records) == 200
    rows, tools, sessions = [], Counter(), []
    entries = read(OUT/'manifest.json')['entries']
    assert set(scores) == {e['tag'] for e in entries}
    for e in entries:
        tag = e['tag']
        label = scores[tag]
        assert label['source_sha'] == e['source'] and label['phase']==e['phase']
        assert int(label['alarm'])==int('frame' in e)
        folder = OUT/'episodes'/tag
        decision = folder/'decision.json'
        if not decision.exists():
            raise SystemExit(f'Incomplete cohort: missing {tag}; no final metrics written')
        d = read(decision)
        assert d['tag']==tag
        is_alarm = 'frame' in e
        assert d['status']==('reviewed' if is_alarm else 'no_alarm')
        result = d.get('result',{})
        verdict = result.get('verdict','no_alarm')
        count = Counter()
        if is_alarm:
            assert d['snapshot']==e['snapshot'] and d['frame']==e['frame']
            assert set(result['evidence_frames'])<=set(d['seen'])<=set(range(d['frame']+1))
            trial = folder/d['trial']
            log = load_line(trial/'context.jsonl')
            used = [a for a in log if a.get('tool')]
            assert used[-1]['tool']=='submit_review' and used[-1]['arguments']==result
            assert len(used)==d['calls']
            count.update(x['tool'] for x in used[:-1])
            tools.update(count)
            for rec in load_line(trial/'usage.jsonl'):
                assert rec['model']==MODEL and rec['effort'] in (None,EFFORT)
                sessions.append(rec['usage'])
        rows.append(dict(expert=e['expert'],episode=e['episode'],seed=100,
                         success=int(label['success']), spl=float(label['spl']),
                         alarm=int(is_alarm),frame=e.get('frame',''),
                         source='stop' if e.get('stop') else 'route' if is_alarm else '',
                         forks=e.get('forks',''), verdict=verdict, reads=sum(count.values()),
                         tools=' '.join(f'{k}={v}' for k,v in count.items()), seconds=d.get('seconds',''),
                         **{k:result.get(k,'') for k in ('verified_progress','current_goal','deviation_type',
                            'deviation_anchor','last_correct_frame','actual_choice','expected_choice',
                            'visual_landmarks','reason')},
                         evidence_frames=' '.join(map(str,result.get('evidence_frames',[]))),
                         technical_attempts=len(list(folder.glob('try-*/failure.json')))))
    assert len({(r['expert'],r['episode'],r['seed']) for r in rows})==len(rows)==200
    return rows, dict(source=digest(source), tools=dict(tools), usage_records=len(sessions),
                      input_tokens=sum(s.get('input_tokens',0) for s in sessions),
                      output_tokens=sum(s.get('output_tokens',0) for s in sessions))


def summarize(rows):
    def n(outcome=None, verdict=None, alarm=None):
        return sum((outcome is None or r['success']==outcome) and
                   (verdict is None or r['verdict']==verdict) and
                   (alarm is None or r['alarm']==alarm) for r in rows)
    d = dict(total=len(rows),success=n(1),failure=n(0),spl=statistics.mean(r['spl'] for r in rows),
             alarms=n(alarm=1), failures_alerted=n(0,alarm=1), successes_alerted=n(1,alarm=1),
             read_history=sum(r['reads']>0 for r in rows), reads=sum(r['reads'] for r in rows),
             technical_attempts=sum(r['technical_attempts'] for r in rows))
    for v in ('deviation','false_alarm','uncertain'):
        d[v] = dict(success=n(1,v),failure=n(0,v),total=n(verdict=v))
    d['proxy_correct']=n(0,'deviation')+n(1,'false_alarm')
    d['all_proxy_correct']=d['proxy_correct']+n(1,'no_alarm')
    return d


def main():
    rows,stats = collect()
    groups = {'全体':rows, 'ASENA':[r for r in rows if r['expert']=='asena'],
              'StreamVLN':[r for r in rows if r['expert']=='streamvln'],
              '途中首报':[r for r in rows if r['source']=='route'],
              '拟停首报':[r for r in rows if r['source']=='stop']}
    metrics = {k:summarize(group) for k,group in groups.items()}
    with (HERE/'paired.csv').open('w', encoding='utf-8-sig', newline='') as f:
        out = csv.DictWriter(f,fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)
    save(HERE/'summary.json',dict(utc=utc(), groups=metrics,**stats))
    a=metrics['全体']
    lines=['# MDW 首次报警与 Sol high 复核结果','',
           '使用原生导航最终失败和成功作为报警的代理标签。按专家、任务和 seed 唯一配对。'
           '复核时看不到原生结局。证据不足单列，不算判断正确。','',
           '## 首报复核','',
           '|范围|报警数|原报警代理正确|复核后代理正确|确认的失败|排除的成功|证据不足|调用过历史工具|',
           '|---|---:|---:|---:|---:|---:|---:|---:|']
    for k,d in metrics.items():
        n=d['alarms']
        lines.append('|'+ '|'.join(map(str,[k,n,pct(d['failures_alerted'],n),pct(d['proxy_correct'],n),
                    pct(d['deviation']['failure'],d['failures_alerted']),
                    pct(d['false_alarm']['success'],d['successes_alerted']),d['uncertain']['total'],
                    pct(d['read_history'],n)]))+'|')
    lines.extend(['','## 全部原生轨迹','',
                  '|范围|原版和离线复核共同 SR|共同 SPL|MDW 检出|复核确认的失败|MDW 误报|复核确认的成功轨迹报警|',
                  '|---|---:|---:|---:|---:|---:|---:|'])
    for k in ('全体','ASENA','StreamVLN'):
        d=metrics[k]
        lines.append('|'+ '|'.join([k,pct(d['success'],d['total']),f"{d['spl']:.6f}",
                    pct(d['failures_alerted'],d['failure']),pct(d['deviation']['failure'],d['failure']),
                    pct(d['successes_alerted'],d['success']),pct(d['deviation']['success'],d['success'])])+'|')
    lines += ['', '## 解释范围','',
              '每条只复核首次报警。未报警的轨迹仍在全量分母中。实际动作没有变化，SPL 包含失败。'
              '最终失败可能由报警后的事件导致，成功也可能发生过偏航并自行纠正。'
              '以上不能衡量单次偏航真值、误选点定位准确率或实际接管收益。','',
              f"共 {a['reads']} 次历史查询。仅对已有有效提交的尝试统计工具与用量。技术中断记录 {a['technical_attempts']} 次。",
              '', '[逐条判断和证据帧](paired.csv) · [完整计数](summary.json)']
    (HERE/'results.md').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))


if __name__=='__main__':
    main()
