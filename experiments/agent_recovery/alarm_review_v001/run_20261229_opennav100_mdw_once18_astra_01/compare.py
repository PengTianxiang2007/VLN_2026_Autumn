"""Apply the frozen scorer after the round and compare only matched first-alarm records."""
from collections import Counter
from pathlib import Path
from statistics import mean, median
import csv
import sys

from astra import ROOT, HERE, BASE, BASE_OUT, OUT, MODEL, read, save, utc, digest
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
    assert read(OUT/'policy.json')==dict(lock['policy'],model=MODEL)
    baseline_report.HERE,baseline_report.OUT=HERE,OUT
    baseline_report.MODEL,baseline_report.PREVIOUS=MODEL,BASE
    rows=baseline_report.collect()
    alarms=[r for r in rows if r['alarm']]
    assert len(alarms)==121
    for r in alarms:
        a,b=(root/'episodes'/r['tag'] for root in [BASE_OUT,OUT])
        old,new=(read(p/'decision.json') for p in [a,b])
        assert old['snapshot']==new['snapshot'] and old['frame']==new['frame']
        assert read(a/old['trial']/'initial.json')['frames']==read(b/new['trial']/'initial.json')['frames']
        assert old['result']['verdict']==r['previous']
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
               input_tokens=sum(r['input_tokens'] for r in alarms),output_tokens=sum(r['output_tokens'] for r in alarms),
               usage_records=len(alarms),elapsed=state['elapsed'],technical=extra,
               mean_seconds=round(mean(times),3),median_seconds=round(median(times),3),
               mean_api_seconds=round(mean(r['api_seconds'] for r in alarms),3))
    save(HERE/'summary.json',stats)
    lines=['# 首次报警复核 · Sol high 与 Astra high','',
           '两版按同一专家、episode、seed 和报警帧配对。输入快照、提示、帧号和图像标签均一致。'
           '原生导航成功却判偏航为误报，失败却判误报为误放行。原生成败是代理标签，证据不足单列，不计正确。','',
           '|范围|模型|成功判偏航|失败判误报|失败判偏航|证据不足|按原生成败判断正确|',
           '|---|---|---:|---:|---:|---:|---:|']
    for scope in groups:
        for label,data in [('Sol',previous),('Astra',stats)]:
            r=data['groups'][scope]
            f,s=r['failures_alerted'],r['successes_alerted']
            lines.append('|'+ '|'.join([scope,label,pct(r['deviation']['success'],s),
                         pct(r['false_alarm']['failure'],f),pct(r['deviation']['failure'],f),
                         str(r['uncertain']['total']),pct(r['proxy_correct'],r['alarms'])])+'|')
    a=metrics['全体']
    lines.extend(['','## 全部轨迹与耗时','',
                  f"共 200 条，121 条首报、79 条无报警。原版及两种离线复核的 SR 均为 {pct(a['success'],a['total'])}，含失败 SPL 均为 {a['spl']:.6f}。未改变原生动作。",'',
                  '|模型|全部成功轨迹误报率|平均 token|平均秒|中位秒|','|---|---:|---:|---:|---:|'])
    for label,data in [('Sol · 5 进程',previous),('Astra · 10 进程',stats)]:
        r=data['groups']['全体']
        lines.append(f"|{label}|{pct(r['deviation']['success'],r['success'])}|"
                     f"{(data['input_tokens']+data['output_tokens'])/len(alarms):,.0f}|"
                     f"{data['mean_seconds']:.2f}|{data['median_seconds']:.2f}|")
    lines.extend(['',f"本轮历时 {state['elapsed']:.1f} 秒。正式计入首个有效提交，另有 {len(errors)} 次技术中断。"
                  "两轮并发量和服务时段不同，时间差异不能单独归因于模型。",'',
                  '[配对明细](paired.csv) · [计数与用量](summary.json)'])
    (HERE/'results.md').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))
    print(transitions,extra)


if __name__=='__main__':
    main()
