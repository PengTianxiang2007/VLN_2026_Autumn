"""Pair completed first-alarm verdicts with the previous tool loop and native outcomes."""
from collections import Counter
import csv
from statistics import mean, median
import sys

from evaluate import HERE, OUT, MAX_IMAGES, MODEL, EFFORT, VERDICTS, read, save, digest, utc
from common import MDW
PREVIOUS = HERE.with_name('run_20261229_opennav100_mdw_verdict20_01')
sys.path.insert(0,str(PREVIOUS))
from verdict_report import summarize, pct


def records(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def collect():
    cfg = read(HERE/'launch.json')
    assert cfg['manifest']==digest(OUT/'manifest.json')==read(PREVIOUS/'launch.json')['manifest']
    assert cfg['policy']==digest(OUT/'policy.json')
    native = {r['tag']:r for r in records(MDW/'final/paired.csv')
              if r['variant']=='MDW' and r['tag'].startswith('open_')}
    control = {(r['expert'],r['episode'],r['seed']):r for r in records(PREVIOUS/'paired.csv')}
    entries = read(OUT/'manifest.json')['entries']
    assert len(native)==len(control)==len(entries)==200
    result=[]
    for item in entries:
        tag=item['tag']
        base=native[tag]
        assert base['source_sha']==item['source'] and base['phase']==item['phase']
        old=control[(item['expert'],str(item['episode']),'100')]
        assert old['success']==base['success'] and float(old['spl'])==float(base['spl'])
        folder=OUT/'episodes'/tag
        d=read(folder/'decision.json')
        alarm=int('frame' in item)
        assert tag==d['tag'] and alarm==int(old['alarm'])==int(base['alarm'])==d['calls']
        row=dict(tag=tag,expert=item['expert'],episode=item['episode'],seed=100,success=int(base['success']),
                 spl=float(base['spl']),alarm=alarm,source=old['source'],frame=item.get('frame',''),
                 previous=old['verdict'],verdict='no_alarm',reads=0,calls=d['calls'],
                 previous_seconds=old['seconds'],seconds='',api_seconds='',input_tokens=0,output_tokens=0,
                 images='',technical_attempts=len(list(folder.glob('try-*/failure.json'))))
        if alarm:
            assert d['status']=='reviewed' and d['frame']==item['frame']==int(old['frame'])
            assert d['snapshot']==item['snapshot'] and set(d['result'])=={'verdict'}
            assert d['result']['verdict'] in VERDICTS
            trial=folder/d['trial']
            ids=[n for n,label in read(trial/'initial.json')['frames']]
            assert ids==d['seen']==sorted(set(ids)) and len(ids)<=MAX_IMAGES
            assert ids[0]==0 and ids[-1]==d['frame']
            response=read(trial/'usage.json')
            assert response['model']==MODEL and response['effort'] in (None,EFFORT)
            usage=response['usage']
            row.update(verdict=d['result']['verdict'],images=' '.join(map(str,ids)),
                       seconds=d['seconds'],api_seconds=d['api_seconds'],
                       input_tokens=usage['input_tokens'],output_tokens=usage['output_tokens'])
        else:
            assert d['status']=='no_alarm' and not any(folder.glob('try-*'))
        result.append(row)
    return result


def main():
    state=read(OUT/'status.json')
    if state['phase']!='complete':
        raise SystemExit('Some first alarms have no verdict yet')
    rows=collect()
    alerts=[r for r in rows if r['alarm']]
    assert len(alerts)==121
    with (HERE/'paired.csv').open('w',newline='',encoding='utf-8-sig') as f:
        out=csv.DictWriter(f,fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)
    groups={'全体':rows,'ASENA':[r for r in rows if r['expert']=='asena'],
            'StreamVLN':[r for r in rows if r['expert']=='streamvln'],
            '途中首报':[r for r in alerts if r['source']=='route'],
            '拟停首报':[r for r in alerts if r['source']=='stop']}
    metrics={name:summarize(g) for name,g in groups.items()}
    old=read(PREVIOUS/'summary.json')
    transitions=Counter(r['previous']+' -> '+r['verdict'] for r in alerts)
    failures=list((OUT/'episodes').glob('*/try-*/failure.json'))
    usage=[read(p.with_name('usage.json')).get('usage') or {} for p in failures if p.with_name('usage.json').exists()]
    attempts=dict(errors=dict(Counter(read(p)['error'] for p in failures)),
                  worker_seconds=round(sum(read(p)['seconds'] for p in failures),3),
                  recorded_tokens=sum(x.get('input_tokens',0)+x.get('output_tokens',0) for x in usage))
    stats=dict(utc=utc(),groups=metrics,transitions=dict(transitions),policy=digest(OUT/'policy.json'),
               input_tokens=sum(r['input_tokens'] for r in alerts),output_tokens=sum(r['output_tokens'] for r in alerts),
               usage_records=len(alerts),mean_seconds=round(mean(r['seconds'] for r in alerts),3),
               median_seconds=round(median(r['seconds'] for r in alerts),3),
               mean_api_seconds=round(mean(r['api_seconds'] for r in alerts),3),
               frame_counts=dict(Counter(len(r['images'].split()) for r in alerts)),
               elapsed=state['elapsed'],technical=attempts)
    save(HERE/'summary.json',stats)
    lines=['# 单次复核与单字段多轮复核的配对结果','',
           '按原生轨迹最终成败衡量，失败判偏航、成功判误报视为正确。证据不足单列，不计正确。此处无法衡量报警时刻的真实偏航或交还后的导航收益。','',
           '|范围|多轮正确|单次正确|失败判偏航|失败判误报|成功判误报|证据不足|',
           '|---|---:|---:|---:|---:|---:|---:|']
    for name,m in metrics.items():
        n=m['alarms']
        f,s=m['failures_alerted'],m['successes_alerted']
        lines.append('|'+ '|'.join([name,pct(old['groups'][name]['proxy_correct'],n),pct(m['proxy_correct'],n),
                    pct(m['deviation']['failure'],f),pct(m['false_alarm']['failure'],f),
                    pct(m['false_alarm']['success'],s),str(m['uncertain']['total'])])+'|')
    a=metrics['全体']
    lines+=['','## 全部原生轨迹','',
            f"原版与此次离线复核的 SR 均为 {pct(a['success'],a['total'])}，含失败平均 SPL 均为 {a['spl']:.6f}。"
            f"只将确认偏航视为报警，失败检出 {pct(a['deviation']['failure'],a['failure'])}，"
            f"成功轨迹误报 {pct(a['deviation']['success'],a['success'])}。",'',
            '## 每条首报的开销','',
            '|版本|平均调用次数|平均输入与输出 token 合计|平均秒|中位秒|',
            '|---|---:|---:|---:|---:|']
    for label,d,field in [('多轮 · 20 进程',old,'previous_seconds'),('单次 · 5 进程',stats,'seconds')]:
        times=[float(r[field]) for r in alerts]
        lines.append(f"|{label}|{d['usage_records']/121:.2f}|{(d['input_tokens']+d['output_tokens'])/121:,.0f}|"
                     f"{mean(times):.2f}|{median(times):.2f}|")
    lines+=['',f"本轮并行总用时 {state['elapsed']:.1f} 秒，中断尝试 {len(failures)} 次。"
            "表中用量与时间统计每条成功提交的尝试。并发量和服务时段不同，耗时差异不能单独归因于选图或调用次数。",
            '','[配对判决与帧号](paired.csv) · [计数和用量](summary.json)']
    (HERE/'results.md').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))
    print(dict(transitions),attempts)


if __name__=='__main__':
    main()
