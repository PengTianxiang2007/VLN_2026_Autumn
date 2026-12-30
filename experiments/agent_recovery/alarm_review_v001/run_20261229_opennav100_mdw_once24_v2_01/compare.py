"""Apply the frozen scorer after the round and compare only matched first-alarm records."""
from collections import Counter
from pathlib import Path
from statistics import mean, median
import csv
import sys

from run_v2 import ROOT, HERE, BASE, BASE_OUT, OUT, frozen, v2, read, save, utc, digest
MODEL = frozen.MODEL
sys.path.insert(0,str(BASE))
import report as baseline_report
from verdict_report import summarize, pct


def main():
    state=read(OUT/'status.json')
    if state['phase']!='complete':
        raise SystemExit('No report until every first alarm has a verdict')
    lock=read(BASE/'locked.json')
    assert Path(baseline_report.__file__).resolve()==BASE/'report.py'
    assert digest(BASE/'report.py')==lock['sha256'][str((BASE/'report.py').relative_to(ROOT))]
    policy=read(OUT/'policy.json')
    for key,value in lock['policy'].items():
        if key!='max_images' and key!='sources':
            assert policy[key]==value
    assert policy['max_images']==v2.MAX_IMAGES
    assert policy['selector']=='alarm_review_v2.prepare_input'
    assert lock['policy']['sources'].items() <= policy['sources'].items()
    baseline_report.MAX_IMAGES=v2.MAX_IMAGES
    baseline_report.HERE,baseline_report.OUT=HERE,OUT
    baseline_report.MODEL,baseline_report.PREVIOUS=MODEL,BASE
    rows=baseline_report.collect()
    alarms=[r for r in rows if r['alarm']]
    assert len(alarms)==121
    for r in alarms:
        a,b=(root/'episodes'/r['tag'] for root in [BASE_OUT,OUT])
        old,new=(read(p/'decision.json') for p in [a,b])
        assert old['snapshot']==new['snapshot'] and old['frame']==new['frame']
        initial_v1=dict(read(a/old['trial']/'initial.json')['frames'])
        initial_v2=dict(read(b/new['trial']/'initial.json')['frames'])
        assert initial_v1.items() <= initial_v2.items()
        assert len(initial_v2)==min(v2.MAX_IMAGES,new['frame']+1)
        r['added_frames']=' '.join(map(str,sorted(initial_v2.keys()-initial_v1.keys())))
        assert old['result']['verdict']==r['previous']
    for r in rows:
        r.setdefault('added_frames','')
    with (HERE/'paired.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    groups={'全体':rows,'ASENA':[r for r in rows if r['expert']=='asena'],
            'StreamVLN':[r for r in rows if r['expert']=='streamvln'],
            '途中首报':[r for r in alarms if r['source']=='route'],
            '拟停首报':[r for r in alarms if r['source']=='stop']}
    metrics={k:summarize(g) for k,g in groups.items()}
    transitions={str(s):dict(Counter(r['previous']+' -> '+r['verdict'] for r in alarms
                                      if r['success']==s)) for s in (0,1)}
    errors=list((OUT/'episodes').glob('*/try-*/failure.json'))
    partial=[read(f.with_name('usage.json')).get('usage') or {} for f in errors if f.with_name('usage.json').exists()]
    previous=read(BASE/'summary.json')
    times=[r['seconds'] for r in alarms]
    extra=dict(errors=dict(Counter(read(f)['error'] for f in errors)),
               unused_responses=len(partial),worker_seconds=round(sum(read(f)['seconds'] for f in errors),3),
               recorded_tokens=sum(u.get('input_tokens',0)+u.get('output_tokens',0) for u in partial))
    stats=dict(utc=utc(),model=MODEL,baseline=str(BASE.name),groups=metrics,transitions=transitions,
               policy=digest(OUT/'policy.json'),workers=state['workers'],
               frame_counts=dict(Counter(len(r['images'].split()) for r in alarms)),
               input_tokens=sum(r['input_tokens'] for r in alarms),output_tokens=sum(r['output_tokens'] for r in alarms),
               usage_records=len(alarms),elapsed=state['elapsed'],technical=extra,
               mean_seconds=round(mean(times),3),median_seconds=round(median(times),3),
               mean_api_seconds=round(mean(r['api_seconds'] for r in alarms),3))
    save(HERE/'summary.json',stats)
    lines=['# 首次报警复核 · V1 与 V2 增补画面对照','',
           '按专家、episode、seed 和报警帧配对，使用相同的 Sol high、首报快照和提示。V2 保留 V1 的全部图片与标签，增加最多 6 张图片。'
           '以原生导航最终成败为代理标签。成功判无偏航和失败判偏航计为正确。证据不足单列，不计正确。','',
           '|范围|版本|成功判偏航|失败误放行|失败判偏航|证据不足|按原生成败判断正确|',
           '|---|---|---:|---:|---:|---:|---:|']
    for scope in groups:
        for label,data in [('V1',previous),('V2',stats)]:
            r=data['groups'][scope]
            f,s=r['failures_alerted'],r['successes_alerted']
            lines.append('|'+ '|'.join([scope,label,pct(r['deviation']['success'],s),
                         pct(r['false_alarm']['failure'],f),pct(r['deviation']['failure'],f),
                         str(r['uncertain']['total']),pct(r['proxy_correct'],r['alarms'])])+'|')
    a=metrics['全体']
    lines.extend(['','## 同一条轨迹上的判决变化','',
                  '以下仅列出判决有变化的轨迹。两版判决相同的轨迹也计入上表。','',
                  '|原生导航|V1|V2|轨迹数|','|---|---|---|---:|'])
    names={'deviation':'偏航','false_alarm':'无偏航','uncertain':'证据不足'}
    for group,label in [('1','成功'),('0','失败')]:
        for move,count in sorted(transitions[group].items()):
            first,second=move.split(' -> ')
            if first!=second:
                lines.append(f'|{label}|{names[first]}|{names[second]}|{count}|')
    lines.extend(['','## 全部轨迹与耗时','',
                  f"共 200 条，121 条首报、79 条无报警。原版及两种离线复核的 SR 均为 {pct(a['success'],a['total'])}，含失败 SPL 均为 {a['spl']:.6f}。未改变原生动作。",'',
                  '|版本|全部成功轨迹误报率|平均 token|平均秒|中位秒|','|---|---:|---:|---:|---:|'])
    for label,data in [('V1 · 5 进程',previous),('V2 · 10 进程',stats)]:
        r=data['groups']['全体']
        lines.append(f"|{label}|{pct(r['deviation']['success'],r['success'])}|"
                     f"{(data['input_tokens']+data['output_tokens'])/len(alarms):,.0f}|"
                     f"{data['mean_seconds']:.2f}|{data['median_seconds']:.2f}|")
    lines.extend(['',f"本轮历时 {state['elapsed']:.1f} 秒。每条首报计入首个有效判决，共有 {len(errors)} 次技术中断。"
                  "两轮并发量和服务时段不同，时间差异不能单独归因于图片数量。",'',
                  '[配对明细](paired.csv) · [计数与用量](summary.json)'])
    (HERE/'results.md').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))
    print(transitions,extra)


if __name__=='__main__':
    main()
