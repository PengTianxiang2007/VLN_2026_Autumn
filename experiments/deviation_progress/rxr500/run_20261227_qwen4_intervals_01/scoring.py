"""Pair the FP8 14/18-step replays with the earlier FP8 results on the same recordings."""
import csv
from statistics import mean
from context import CLOCKS, FP8, HERE, engine, inputs, load, save, utc
from compare import read

def score():
    rows=read(FP8)
    for arm,c,p in engine.jobs(inputs()):
        r=load(p/'result.json')
        assert r['model']==engine.MODEL.name and r['sha']==c['sha'] and r['arm']==arm and r['seed']==2
        assert r['checks']==c[arm] and r['expert']==c['expert']
        row=rows[c['group'],c['key']]
        assert row['expert']==c['expert'] and int(row['seed'])==100
        row.update({arm+'_alarm':int(r['first'] is not None),arm+'_early':int(r['early']),
            arm+'_first':r['first']['end'] if r['first'] else '',arm+'_calls':r['calls'],
            arm+'_checks':r['checks'],arm+'_retries':r['technical_retries']})
    with (HERE/'paired.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(next(iter(rows.values()))))
        writer.writeheader()
        writer.writerows(rows.values())
    lines=['# FP8 固定间隔离线对比','',utc(),'',
           '两个新间隔与之前的 FP8 回放使用同一批导航记录。全程包含拟停，途中不含拟停。','',
           '|数据集|专家|监督|原始及纯监督 SR|共同 SPL|全程失败检出|全程成功误报|途中失败检出|途中成功误报|调用数|',
           '|---|---|---|---|---|---|---|---|---|---|']
    summary={}
    for group in ['all','open','F']:
        for expert in ['all','asena','streamvln']:
            subset=[r for r in rows.values() if group in ('all',r['group']) and expert in ('all',r['expert'])]
            for arm in ('adaptive','fixed10',*CLOCKS):
                n=len(subset)
                success=sum(int(r['success']) for r in subset)
                spl=mean(float(r['spl']) for r in subset)
                calls=sum(int(r[arm+'_calls']) for r in subset)
                data=dict(n=n,success=success,sr=success/n,spl=spl,calls=calls)
                cells=[group,expert,arm,f'{success}/{n} ({success/n:.1%})',f'{spl:.6f}']
                for field in ['alarm','early']:
                    for ok in [0,1]:
                        a=[r for r in subset if int(r['success'])==ok]
                        hits=sum(int(r[arm+'_'+field]) for r in a)
                        data[field+('_fp' if ok else '_tp')]=dict(n=len(a),hits=hits)
                        cells.append(f'{hits}/{len(a)} ({hits/len(a):.1%})' if a else '暂无')
                summary['/'.join([group,expert,arm])]=data
                lines.append('| '+' | '.join(cells+[str(calls)])+' |')
    save(HERE/'summary.json',summary)
    (HERE/'results.md').write_text('\n'.join(lines)+'\n')
